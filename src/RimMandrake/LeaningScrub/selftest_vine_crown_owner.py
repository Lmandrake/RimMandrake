"""Crown owner-lane raw facts; this test advances no native flyer."""
import copy
import unittest
import vine_crown_owner as C


class Crown(unittest.TestCase):
 def test_cap_transit_busy_originals_and_actual_launch_cannot_be_fixture_labels(self):
  members=[dict(id='r',member=True,idle=True,resident=True,heading=False,grounded=True,job='Wait',job_id='rwait'),dict(id='idle',member=True,idle=True,resident=False,heading=False,grounded=True,job='Wait',job_id='iwait'),dict(id='busy',member=True,idle=False,resident=False,heading=False,grounded=True,job='Wait',job_id='forced')]
  plant=dict(id='stand',at=[10,10],crown=dict(cap=2,settle_radius=3,members=members))
  start=dict(map=1,tick=100,plants=[plant]);cloud=copy.deepcopy(start);cloud['tick']=600;cloud['plants'][0]['crown']['members'][1].update(resident=True,job='Goto',job_id='send')
  send=dict(kind='native_crown_send',plant='stand',actor='idle',natural=True,accepted=True,before=dict(plant=copy.deepcopy(plant)),after=dict(grounded=False),job='Goto',job_id='send',target=[11,10])
  data=dict(originals=['r','idle','busy'],busy='busy',frames=[start,cloud],packet=dict(complete=True,events=[send]))
  self.assertEqual(C.faults(data),[])
  changes=[lambda r:r['packet']['events'][0].update(natural=False),lambda r:r['packet']['events'][0]['after'].update(grounded=True),lambda r:r['frames'][1]['plants'][0]['crown']['members'][2].update(heading=True),lambda r:r['frames'][1]['plants'][0]['crown']['members'][2].update(job_id='stolen'),lambda r:r['frames'][1]['plants'][0]['crown']['members'][1].update(id='replacement'),lambda r:r['packet']['events'][0].update(target=[90,90]),lambda r:r['frames'][1]['plants'][0]['crown']['members'][1].update(resident=False)]
  for mutate in changes:
   bad=copy.deepcopy(data);mutate(bad);self.assertTrue(C.faults(bad))
  print('native owner Crown instrument worst=0 false cap/flight accepts; limit=0; cases=8')

 def test_rejects_already_resident_heading_nonmember_send_and_missing_crown_frame(self):
  members=[dict(id='r',member=True,idle=True,resident=True,heading=False,grounded=True,job='Wait',job_id='rwait'),dict(id='idle',member=True,idle=True,resident=False,heading=False,grounded=True,job='Wait',job_id='iwait'),dict(id='busy',member=True,idle=False,resident=False,heading=False,grounded=True,job='Wait',job_id='forced')]
  plant=dict(id='stand',at=[10,10],crown=dict(cap=2,settle_radius=3,members=members))
  start=dict(map=1,tick=100,plants=[plant]);cloud=copy.deepcopy(start);cloud['tick']=600;cloud['plants'][0]['crown']['members'][1].update(resident=True,job='Goto',job_id='send')
  send=dict(kind='native_crown_send',plant='stand',actor='idle',natural=True,accepted=True,before=dict(plant=copy.deepcopy(plant)),after=dict(grounded=False),job='Goto',job_id='send',target=[11,10])
  data=dict(originals=['r','idle','busy'],busy='busy',frames=[start,cloud],packet=dict(complete=True,events=[send]))
  # Already-resident actor sent while outside idle candidate never moves/arrives.
  res_send=copy.deepcopy(data)
  res_send['frames'][1]['plants'][0]['crown']['members'][1].update(resident=False,job='Wait',job_id='iwait')
  res_send['packet']['events'][0]['actor']='r'
  self.assertTrue(C.faults(res_send),'already-resident send must be rejected')
  # Already-heading candidate sent.
  heading_send=copy.deepcopy(data)
  heading_send['packet']['events'][0]['before']['plant']['crown']['members'][1]['heading']=True
  self.assertTrue(C.faults(heading_send),'already-heading send must be rejected')
  # Non-member candidate sent.
  nonmember_send=copy.deepcopy(data)
  nonmember_send['packet']['events'][0]['before']['plant']['crown']['members'][1]['member']=False
  self.assertTrue(C.faults(nonmember_send),'non-member send must be rejected')
  # Frame missing its Crown plant (hiding a replaced busy job between frames[0] and frames[1]).
  missing_crown=copy.deepcopy(data)
  missing_crown['frames'][0]['plants']=[]
  missing_crown['frames'][1]['plants'][0]['crown']['members'][2]['job_id']='stolen'
  self.assertTrue(C.faults(missing_crown),'frame missing Crown stand must be rejected')
  print('native owner Crown gate/frame guard worst=0 false accepts; limit=0; cases=4')


if __name__=='__main__':unittest.main()
