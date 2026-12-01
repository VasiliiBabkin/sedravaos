import os,tempfile,unittest
from point_contract import Contract

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.c=Contract(os.path.join(self.tmp.name,"model.db"))
        for o in (1,2,3):
            self.c.add(o,10)
            for p in ("a","b"):self.c.grant(p,o,3)
    def tearDown(self):
        self.c.db.close();self.tmp.cleanup()
    def snap(self,p,*o):
        status,answer=self.c.snapshot(p,o);self.assertEqual(status,"OK");return answer[0]
    def test_disjoint(self):
        a=self.snap("a",1);b=self.snap("b",2)
        self.assertEqual(self.c.commit("a",a,{1:11}),"Committed")
        self.assertEqual(self.c.commit("b",b,{2:12}),"Committed")
    def test_overlap(self):
        a=self.snap("a",1);b=self.snap("b",1)
        self.assertEqual(self.c.commit("a",a,{1:11}),"Committed")
        self.assertEqual(self.c.commit("b",b,{1:12}),"Conflict")
    def test_read_dependency_write_skew(self):
        a=self.snap("a",1,2);b=self.snap("b",1,2)
        self.assertEqual(self.c.commit("a",a,{1:0}),"Committed")
        self.assertEqual(self.c.commit("b",b,{2:0}),"Conflict")
        self.assertEqual(self.c._row(2)[2],10)
    def test_atomic_multiple(self):
        t=self.snap("a",1,2)
        self.assertEqual(self.c.commit("a",t,{1:11,2:12}),"Committed")
        self.assertEqual(self.c.snapshot("b",(1,2))[1][1],((1,11),(2,12)))
    def test_no_partial_on_denial(self):
        t=self.snap("a",1,2);self.c.revoke("a",2)
        self.assertEqual(self.c.commit("a",t,{1:11,2:12}),"Denied")
        self.assertEqual(self.c._row(1)[2],10)
    def test_revoke_before_conflict(self):
        a=self.snap("a",1);b=self.snap("b",1)
        self.c.commit("b",b,{1:20});self.c.revoke("a",1)
        self.assertEqual(self.c.commit("a",a,{1:11}),"Denied")
    def test_classification_dependency(self):
        a=self.snap("a",1,2);self.c.classify(2)
        self.assertEqual(self.c.commit("a",a,{1:11}),"Denied")
        self.assertEqual(self.c.snapshot("a",(2,)),("Denied",None))
    def test_cross_principal(self):
        a=self.snap("a",1)
        self.assertEqual(self.c.commit("b",a,{1:11}),"Denied")
    def test_cross_store(self):
        a=self.snap("a",1);other=Contract(os.path.join(self.tmp.name,"other.db"))
        try:
            other.add(1,10);other.grant("a",1,3)
            self.assertEqual(other.commit("a",a,{1:11}),"Denied")
        finally:other.db.close()
    def test_checkout_aba(self):
        a=self.snap("a",1);old=self.c._row(1)[1]
        b=self.snap("b",1);self.c.commit("b",b,{1:11})
        self.c.checkout({1:old})
        self.assertEqual(self.c.commit("a",a,{1:12}),"Conflict")
        self.c.revoke("a",1);self.c.checkout({1:old})
        self.assertEqual(self.c.snapshot("a",(1,)),("Denied",None))
    def test_missing_write_dependency(self):
        t=self.snap("a",1)
        self.assertEqual(self.c.commit("a",t,{2:1}),"Rejected")
    def test_unchanged_version(self):
        a=self.snap("a",1,2);v=self.c._row(2)[1]
        self.assertEqual(self.c.commit("a",a,{1:11,2:10}),"Committed")
        self.assertEqual(self.c._row(2)[1],v)
    def test_domain_executor(self):
        self.c.db.execute("UPDATE objects SET governed=1 WHERE id IN (1,2)")
        a=self.snap("a",1,2)
        self.assertEqual(self.c.commit("a",a,{1:5,2:15}),"Denied")
        self.assertEqual(self.c.commit("a",a,{1:5,2:16},"transfer-1-2"),"Rejected")
        self.assertEqual(self.c.commit("a",a,{1:5,2:15},"transfer-1-2"),"Committed")
    def test_domain_missing_dependency(self):
        self.c.db.execute("UPDATE objects SET governed=1 WHERE id IN (1,2)")
        a=self.snap("a",1)
        self.assertEqual(self.c.commit("a",a,{1:5},"transfer-1-2"),"Denied")
    def test_expired_token(self):
        a=self.snap("a",1)
        for _ in range(self.c.TTL+1):self.snap("b",3)
        self.assertEqual(self.c.commit("a",a,{1:11}),"Denied")
    def test_bounds_duplicate(self):
        self.assertEqual(self.c.snapshot("a",(1,1)),("Rejected",None))
        self.assertEqual(self.c.snapshot("a",tuple(range(17))),("Rejected",None))
        self.c.MAX_TOKENS=2
        self.snap("a",1);self.snap("b",2)
        self.assertEqual(self.c.snapshot("a",(3,)),("Busy",None))
    def test_noop_does_not_make_new_version(self):
        a=self.snap("a",1);v=self.c._row(1)[1]
        self.assertEqual(self.c.commit("a",a,{1:10}),"Committed")
        self.assertEqual(self.c._row(1)[1],v)

if __name__=="__main__":unittest.main(verbosity=2)
