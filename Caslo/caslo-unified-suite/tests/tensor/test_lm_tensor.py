import random
import pytest
pytest.importorskip("torch")
import torch
from caslo_lm.tensor import encode_values_tensor,decode_tensor,canonicalize_tensor,fold_tensor,resolve_tensor
from caslo_live.zeckendorf import encode,decode


def test_theorem_i_tensor_zeckendorf_equivalence():
    rng=random.Random(9); vals=[rng.randrange(0,100000) for _ in range(512)]
    z=encode_values_tensor(vals,32)
    assert [int(x) for x in decode_tensor(z)]==vals
    for i,v in enumerate(vals[:100]): assert tuple(int(x) for x in z[i].tolist()[:len(encode(v))])==encode(v)


def test_tensor_canonicalization_transient():
    transient=torch.tensor([[2,1,0,0,0,0,0,0],[0,3,1,0,0,0,0,0]],dtype=torch.int64)
    z=canonicalize_tensor(transient)
    assert torch.equal(decode_tensor(z),decode_tensor(transient))


def test_tensor_fold_equivalence():
    a=encode_values_tensor([1,2,7,55],16); b=encode_values_tensor([3,5,8,34],16)
    c=fold_tensor(a,b)
    assert [int(x) for x in decode_tensor(c)]==[4,7,15,89]


def test_tensor_resolver_total_order():
    support=torch.tensor([[4,4,3],[2,2,2]]); activity=torch.tensor([[7,5,1],[4,4,4]]); cycles=torch.tensor([[1,2,1],[3,2,2]]); token=torch.tensor([[10,11,12],[9,8,7]])
    out=resolve_tensor(support,activity,cycles,token)
    assert out.tolist()==[1,2]
