from app.risk import assess
def test_same_transfer_differs_by_bank():
 assert assess("bank_a",30000)["authentication"]=="BIOMETRIC"
 assert assess("bank_b",30000)["authentication"]=="JWT"
def test_threshold():assert assess("bank_b",51000)["required"] is True
