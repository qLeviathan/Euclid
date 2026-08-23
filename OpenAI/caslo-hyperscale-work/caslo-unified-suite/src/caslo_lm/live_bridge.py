from __future__ import annotations
from caslo_live.transport import InjectionCommand

class LiveLanguageController:
    """Bridge deterministic language resolution to the existing live FPGA harness.

    The reference model decides a token and a schedule from a shadow canonical state. The command is then sent to the device.
    Device trace remains authoritative for physical execution; reference state is only the parity oracle.
    """
    def __init__(self,model,device): self.model=model; self.device=device
    def generate_command(self):
        token,record=self.model.generate_step()
        schedule=record["winner"]["best_schedule"]
        cmd=InjectionCommand(token,temporal_base=self.model.temporal_base,schedule=schedule)
        self.device.send(cmd)
        return cmd,record
