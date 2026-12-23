import unittest
import monitor as m

def sample(total, value):
    return dict(uploadTotal=total,downloadTotal=2*total,connections=[
        dict(id='a',upload=value,download=2*value,chains=['node','group'],
             metadata=dict(sourcePort='1',host='example.com'))])

class Metrics(unittest.TestCase):
    def test_gap_and_reset(self):
        old,new=sample(10,5),sample(17,9)
        self.assertEqual(m.delta(old,new,{'1':'Browser'}),[
            ('代理','Browser','example.com',4,8),('未知','未归因','短连接等',3,6)])
        self.assertEqual(m.delta(new,old,{}),[])
        self.assertEqual(m.delta(new,new,{}),[])

    def test_new_direct(self):
        new=sample(4,4)
        new['connections'][0].update(id='b',chains=['DIRECT'])
        self.assertEqual(m.delta(sample(0,0),new,{})[0][0],'直连')

    def test_retention(self):
        with m.sqlite3.connect(':memory:') as db:
            db.execute('CREATE TABLE traffic(t INTEGER)')
            db.execute('INSERT INTO traffic VALUES (9),(10),(11)')
            m.prune(db, m.days*86400+10)
            self.assertEqual(db.execute('SELECT t FROM traffic').fetchall(),[(10,),(11,)])
