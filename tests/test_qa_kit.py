import unittest
from unittest.mock import patch

from qa_study.delivery import join
from qa_study.portable_score import F,T,U,check,counts,digest,evaluate


def row(i):
    return dict(id=str(i),text='Shared claim',context={},
                evidence=[dict(question='When?',answer=str(i))])


def label(r,y,p='test'):
    return dict(id=r['id'],verdict=y,packet=digest(r),panel=p,event='x')


class KitTest(unittest.TestCase):
    def test_news_metrics(self):
        labels = [label(row(i),y) for i,y in enumerate([F,F,F,T,T])]
        pred = {str(i):y for i,y in enumerate([U,T,F,T,F])}
        self.assertEqual(counts(labels,pred),dict(n=5,refuted=3,strict=1,missed=2,
                         abstain=1,invalid=0,supported=2,correct=2,accuracy=.4,fp=1))
        self.assertNotIn('accuracy',counts(labels[:3],pred))
        self.assertNotIn('fp',counts(labels[:3],pred))

    @patch('qa_study.portable_score.NEWS',{'test':(1,1)})
    def test_incomplete_and_invalid(self):
        labels = [label(row(i),y) for i,y in enumerate([F,T])]
        for rows in (labels[:1],labels+[labels[0]],[labels[1],{'id':'0'}]):
            with self.assertRaises(ValueError):
                evaluate(labels,rows,'verdict','news')
        out = evaluate(labels,[labels[1],{'id':'0','verdict':'other'}],'verdict','news')['test']
        self.assertEqual((out['correct'],out['missed'],out['invalid'],out['strict']),(1,1,1,0))

    @patch('qa_study.portable_score.PAIRS',{'absence':(1,U)})
    def test_controls(self):
        docs = [row(1),row(2)]
        keys = [label(docs[0],T,'absence'),label(docs[1],U,'absence')]
        self.assertEqual(len(check(docs,keys[::-1],'controls')),2)
        guess = [dict(id='1',C=T),dict(id='2',C=F)]
        self.assertEqual(evaluate(keys,guess,'C','controls')['absence']['both_correct'],0)
        guess[1]['C'] = U
        self.assertEqual(evaluate(keys,guess[::-1],'C','controls')['absence']['both_correct'],1)
        keys[1]['verdict'] = T
        with self.assertRaises(ValueError):
            check(docs,keys,'controls')

    def test_field_projection(self):
        docs = [row(1),row(2)]
        keys = [dict(label(r,F,'av_risk'),article='hidden',input_sha256=digest(r)) for r in docs]
        items = list(join(docs,keys[::-1],'direct'))
        self.assertEqual([ip for _,ip,_ in items],docs)
        for kind,r,k in items:
            self.assertEqual(kind,'news')
            self.assertEqual(set(k),{'id','group','panel','verdict','packet'})
            self.assertEqual(digest(r),k['packet'])
