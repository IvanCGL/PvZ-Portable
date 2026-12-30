"""Synthetic protocol fixtures only."""
import unittest
from milestones import LEGACY, MEASUREMENT, evaluate, read_metric, Milestones
from spatial_history import prerequisites
from strategy_memory import StrategyMemory


class Filters(unittest.TestCase):
    def setUp(self):
        self.f = dict(area=[[r,c] for r in range(2) for c in range(3)],
                      plants=[], catalog=list(prerequisites()))
        for name,row,layer,width,flag in [
            ('cob_cannon',0,'main',2,True), ('lily_pad',0,'base',1,False),
            ('sunflower',1,'main',1,False), ('pumpkin',1,'armor',1,True)]:
            self.f['plants'].append(dict(type=name,row=row,col=0,width=width,
                                         occupied_layer=layer,working=flag))

    def read(self, metric, **filters):
        return read_metric(metric,filters,self.f)

    def test_aliases(self):
        for val in ('cob_cannon','plant.cob_cannon',['cob_cannon','plant.cob_cannon']):
            self.assertEqual(self.read('count',type=val),1)
            self.assertEqual(self.read('occupied',type=val),2)
            self.assertEqual(self.read('cols',type=val,cols=[1]),1)
        self.assertEqual(self.read('count',type=['plant.cob_cannon','sunflower']),2)
        self.assertEqual(self.read('count',type='peashooter'),0)

    def test_unknown(self):
        for val in ('cob','plant.plant.sunflower',[],['sunflower','bogus'],None,[{}]):
            t=dict(conditions=[['count',dict(type=val),'eq',0]])
            x=evaluate(t,self.f)
            self.assertIsNone(x['met'])
            self.assertTrue(x['tests'][0]['issues'])
        self.assertIsNone(self.read('rows',working=1))

    def test_layers(self):
        self.assertEqual(self.read('count'),4)
        self.assertEqual(self.read('occupied'),3)
        self.assertEqual(self.read('count',layer='base'),1)
        self.assertEqual(self.read('count',layer='armor'),1)
        self.assertEqual(self.read('rows',layer='main'),2)
        self.assertEqual(self.read('rows',layer='main',working=True),1)
        self.assertEqual(self.read('cols',working=True,rows=[0],cols=[0,1]),2)
        self.assertEqual(self.read('count',working=False),2)
        self.assertFalse(self.read('present',working=True,type='sunflower'))
        self.f['plants'][0].pop('working')
        self.assertIsNone(self.read('working'))
        self.assertIsNone(self.read('rows',working=False))
        self.assertEqual(self.read('rows',working=False,rows=[1]),1)
        self.assertEqual(self.read('count'),4)

    def test_protocol(self):
        self.assertIsNone(read_metric('rows',dict(type=['sunflower']),self.f,LEGACY))
        self.assertEqual(read_metric('rows',dict(type='sunflower'),self.f,LEGACY),1)
        cfg=dict(format='milestone-v1',initial='[]')
        self.assertEqual(StrategyMemory(cfg).milestones.measurement,LEGACY)
        self.assertEqual(StrategyMemory(dict(cfg,measurement=MEASUREMENT)).milestones.export()['measurement'],MEASUREMENT)
        with self.assertRaises(ValueError):
            Milestones('[]','unregistered')


class Archive(unittest.TestCase):
    def test_historical_readings(self):
        from milestone_review import BASE, measure
        from pilot_record import steps
        if not (BASE/'milestones.json').exists():
            self.skipTest('Local milestone archive required')
        report = measure()
        # Independent physical vs working check using the submitted names.
        conditions = report['cycle']['targets'][1]['conditions']
        names = {v.split('.')[-1] for v in conditions[0][1]['type']}
        single = conditions[1][1]['type'].split('.')[-1]
        for (_,_,t),r in zip(steps(BASE/'game.jsonl'),report['track']):
            plants = [p for p in t['observation']['plants'] if p['occupied_layer'] is not None]
            group = [p for p in plants if p['type'] in names]
            self.assertEqual(r['legacy'][2:],[None,None])
            self.assertEqual(r['offline'][2:],[
                len({p['row'] for p in group}),
                sum(p['working'] for p in plants if p['type']==single)])
            if r['phase']=='seed_selection':
                self.assertEqual(r['offline'][2],len({p['row'] for p in group if p['working']}))
