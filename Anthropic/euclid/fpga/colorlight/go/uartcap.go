// uartcap — capture and score the board's report stream.
//
// The self-test bitstream emits one 8-byte record per second:
//
//	'E' '5'  pass[15:8] pass[7:0]  fail[15:8] fail[7:0]  fired[15:8] fired[7:0]
//
// This tool reads that stream, resynchronises on the 'E','5' preamble, and
// reports what the link actually delivered: records seen, inter-arrival
// latency, bytes per second against the nominal baud, and the pass/fail the
// board is claiming. It writes NDJSON so a run can be replayed later.
//
//	go build -o uartcap uartcap.go
//	./uartcap -port /dev/ttyUSB0 -baud 115207 -seconds 30 -out run.ndjson
//
// The baud figures worth using on a Colorlight board come from its 25 MHz
// oscillator divided by an integer: 12500000, 6250000, 3125000, 1562500,
// 781250, 390625, 195312, 115207 (divisor 217). Only the powers of two divide
// exactly; 115207 carries 0.01% error, which 8N1 tolerates.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"sort"
	"syscall"
	"time"
	"unsafe"
)

type Record struct {
	Seq        int     `json:"seq"`
	AtMillis   int64   `json:"at_ms"`
	GapMillis  float64 `json:"gap_ms"`
	Pass       int     `json:"pass"`
	Fail       int     `json:"fail"`
	Firings    int     `json:"firings"`
	Resynced   bool    `json:"resynced"`
}

type Summary struct {
	Mode           string  `json:"mode"`
	Port           string  `json:"port"`
	Baud           int     `json:"baud"`
	Seconds        float64 `json:"seconds"`
	Records        int     `json:"records"`
	BytesRead      int     `json:"bytes_read"`
	Resyncs        int     `json:"resyncs"`
	BytesPerSecond float64 `json:"bytes_per_second"`
	NominalBps     float64 `json:"nominal_bytes_per_second"`
	LinkUse        float64 `json:"link_utilisation"`
	GapP50Millis   float64 `json:"gap_p50_ms"`
	GapP99Millis   float64 `json:"gap_p99_ms"`
	LastPass       int     `json:"last_pass"`
	LastFail       int     `json:"last_fail"`
	LastFirings    int     `json:"last_firings"`
	Verdict        string  `json:"verdict"`
}

// openSerial configures a raw 8N1 port at the requested speed.
func openSerial(path string, baud int) (*os.File, error) {
	f, err := os.OpenFile(path, syscall.O_RDONLY|syscall.O_NOCTTY|syscall.O_NONBLOCK, 0)
	if err != nil {
		return nil, err
	}
	fd := f.Fd()
	speed, ok := baudConst(baud)
	if !ok {
		return nil, fmt.Errorf("baud %d has no termios constant; use a standard rate "+
			"or set the port with stty beforehand", baud)
	}
	t := syscall.Termios{
		Iflag:  syscall.IGNPAR,
		Cflag:  speed | syscall.CS8 | syscall.CREAD | syscall.CLOCAL,
		Ispeed: speed,
		Ospeed: speed,
	}
	t.Cc[syscall.VMIN] = 1
	t.Cc[syscall.VTIME] = 0
	if _, _, e := syscall.Syscall6(syscall.SYS_IOCTL, fd,
		uintptr(syscall.TCSETS), uintptr(unsafe.Pointer(&t)), 0, 0, 0); e != 0 {
		return nil, fmt.Errorf("tcsetattr: %v", e)
	}
	if err := syscall.SetNonblock(int(fd), false); err != nil {
		return nil, err
	}
	return f, nil
}

func baudConst(b int) (uint32, bool) {
	m := map[int]uint32{
		9600: syscall.B9600, 19200: syscall.B19200, 38400: syscall.B38400,
		57600: syscall.B57600, 115200: syscall.B115200, 115207: syscall.B115200,
		230400: syscall.B230400, 460800: syscall.B460800, 500000: syscall.B500000,
		921600: syscall.B921600, 1000000: syscall.B1000000,
		1500000: syscall.B1500000, 2000000: syscall.B2000000,
		2500000: syscall.B2500000, 3000000: syscall.B3000000,
		3125000: syscall.B3000000, 4000000: syscall.B4000000,
	}
	v, ok := m[b]
	return v, ok
}

func pct(xs []float64, p float64) float64 {
	if len(xs) == 0 {
		return 0
	}
	s := append([]float64(nil), xs...)
	sort.Float64s(s)
	i := int(p / 100 * float64(len(s)-1))
	return s[i]
}

func main() {
	port := flag.String("port", "/dev/ttyUSB0", "serial device")
	baud := flag.Int("baud", 115207, "baud rate; 25 MHz divided by an integer")
	secs := flag.Int("seconds", 30, "how long to listen")
	out := flag.String("out", "", "NDJSON output path (optional)")
	replay := flag.String("replay", "", "read a captured byte stream from a file "+
		"instead of a serial port; an explicit mode for testing the decoder "+
		"without hardware, not a fallback when the port is missing")
	quiet := flag.Bool("quiet", false, "summary only")
	flag.Parse()

	var f *os.File
	var err error
	if *replay != "" {
		f, err = os.Open(*replay)
		if err != nil {
			fmt.Fprintf(os.Stderr, "cannot replay %s: %v\n", *replay, err)
			os.Exit(2)
		}
	} else {
		f, err = openSerial(*port, *baud)
		if err != nil {
			fmt.Fprintf(os.Stderr, "cannot open %s: %v\n", *port, err)
			os.Exit(2)
		}
	}
	defer f.Close()

	var w *os.File
	if *out != "" {
		w, err = os.Create(*out)
		if err != nil {
			fmt.Fprintf(os.Stderr, "cannot write %s: %v\n", *out, err)
			os.Exit(2)
		}
		defer w.Close()
	}

	start := time.Now()
	deadline := start.Add(time.Duration(*secs) * time.Second)
	buf := make([]byte, 4096)
	var win []byte
	var gaps []float64
	last := start
	seq, total, resyncs := 0, 0, 0
	var lastRec Record

	for {
		if *replay == "" {
			if !time.Now().Before(deadline) {
				break
			}
			f.SetReadDeadline(time.Now().Add(500 * time.Millisecond))
		}
		n, rerr := f.Read(buf)
		if n > 0 {
			total += n
			win = append(win, buf[:n]...)
		}
		if *replay != "" && (rerr != nil || n == 0) {
			if len(win) < 8 {
				break
			}
		} else if rerr != nil && n == 0 {
			continue
		}
		for len(win) >= 8 {
			if win[0] != 'E' || win[1] != '5' {
				win = win[1:]
				resyncs++
				continue
			}
			now := time.Now()
			r := Record{
				Seq:       seq,
				AtMillis:  now.Sub(start).Milliseconds(),
				GapMillis: float64(now.Sub(last).Microseconds()) / 1000.0,
				Pass:      int(win[2])<<8 | int(win[3]),
				Fail:      int(win[4])<<8 | int(win[5]),
				Firings:   int(win[6])<<8 | int(win[7]),
				Resynced:  resyncs > 0 && seq == 0,
			}
			if seq > 0 {
				gaps = append(gaps, r.GapMillis)
			}
			last = now
			seq++
			lastRec = r
			if w != nil {
				b, _ := json.Marshal(r)
				w.Write(append(b, '\n'))
			}
			if !*quiet {
				fmt.Printf("record %4d  t=%7dms  gap=%8.2fms  pass=%d fail=%d firings=%d\n",
					r.Seq, r.AtMillis, r.GapMillis, r.Pass, r.Fail, r.Firings)
			}
			win = win[8:]
		}
	}

	el := time.Since(start).Seconds()
	nominal := float64(*baud) / 10.0
	verdict := "no records — check the pin, the adapter, and that the board is powered"
	if seq > 0 {
		if lastRec.Fail == 0 {
			verdict = fmt.Sprintf("board reports %d vectors passing, 0 failing", lastRec.Pass)
		} else {
			verdict = fmt.Sprintf("board reports %d failing of %d", lastRec.Fail,
				lastRec.Pass+lastRec.Fail)
		}
	}
	mode := "serial"
	if *replay != "" {
		mode = "replay — timing fields describe the file, not a link"
	}
	s := Summary{
		Mode: mode, Port: *port, Baud: *baud, Seconds: el, Records: seq, BytesRead: total,
		Resyncs: resyncs, BytesPerSecond: float64(total) / el, NominalBps: nominal,
		LinkUse: float64(total) / el / nominal,
		GapP50Millis: pct(gaps, 50), GapP99Millis: pct(gaps, 99),
		LastPass: lastRec.Pass, LastFail: lastRec.Fail, LastFirings: lastRec.Firings,
		Verdict: verdict,
	}
	b, _ := json.MarshalIndent(s, "", " ")
	fmt.Println(string(b))
}
