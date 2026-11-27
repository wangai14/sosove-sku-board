from copy import deepcopy
from pathlib import Path
import json,unittest
from sku_board import robot_main_panel as bridge,design_robot as robot
from sku_board.tests import test_design_robot as fixtures

class MainPanelBridgeTests(fixtures.DesignRobotTests):
 def setup_binding(self,count=3):
  self.fields={'suiteKey':'jp-landing-page-25','clientKey':'main-conversation','suiteBrief':'日本绿色圆领短袖，不发明材质功能。','mainCount':2 if count==3 else 20,'detailCount':1 if count==3 else 14,'size':'1500x2000','referenceBindings':[{'index':1,'role':'product'}]}
  self.bound=bridge.create(self.store,self.actor,self.fields,self.images,'fixture')
  return self.bound
 def advance(self,key):
  return bridge.step(self.engine,self.store,self.actor,{'sessionId':self.bound['project']['sessionId'],'signature':self.bound['binding']['signature'],'requestId':key})
 def test_real_robot_tools_produce_prompts_without_submitting_images(self):
  p=self.setup_binding();p=self.advance('1');self.assertEqual(p['stage'],'storyboard')
  p=self.advance('2');self.assertEqual(p['stage'],'prompt')
  p=self.advance('3');self.assertTrue(p['ready']);self.assertEqual(len(p['suitePages']),3)
  self.assertEqual([e['tool'] for e in p['project']['events']],['analyze_images','load_design_rules','plan_storyboard','write_page_prompts'])
  self.assertEqual(p['suitePages'][0]['modelPrompt'],p['project']['pages'][0]['resolvedPrompt'])
  self.engine.start_ai_image_job.assert_not_called()
  calls=self.engine.invoke_ai_director_chat.call_count;self.advance('3');self.assertEqual(calls,self.engine.invoke_ai_director_chat.call_count)
 def test_same_input_reuses_session_changed_image_or_brief_starts_new_session(self):
  p=self.setup_binding();self.assertEqual(p['binding'],bridge.create(self.store,self.actor,self.fields,self.images,'fixture')['binding'])
  other=bridge.create(self.store,self.actor,{**self.fields,'suiteBrief':'改变需求'},self.images,'fixture')
  self.assertNotEqual(p['binding']['sessionId'],other['binding']['sessionId'])
  other=bridge.create(self.store,self.actor,self.fields,[('same.png',b'changed','image/png')],'fixture')
  self.assertNotEqual(p['binding']['sessionId'],other['binding']['sessionId'])
 def test_owner_and_signature_checks(self):
  self.setup_binding();sid=self.bound['binding']['sessionId']
  with self.assertRaises(ValueError):bridge.view(self.store,{'username':'other','role':'admin'},sid)
  with self.assertRaises(ValueError):bridge.step(self.engine,self.store,self.actor,{'sessionId':sid,'signature':'wrong','requestId':'1'})
 def test_34_map_runs_one_four_page_checkpoint_per_http_step(self):
  self.setup_binding(34)
  def call(settings,messages):
   c=json.loads(messages[1]['content'][0]['text'])
   if c['tool']=='analyze_images':return json.dumps(fixtures.analysis()),1
   data=fixtures.board(34);data['pages']=[p for p in data['pages'] if p['page'] in c['pageNumbers']]
   for row in data['pages']:
    if row['page'] in (18,19,20):row.update(kind='white',headline='',labels=[],hasHuman=False)
   return json.dumps(data),1
  self.engine.invoke_ai_director_chat.side_effect=call
  self.advance('a');p=self.advance('b');self.assertEqual(p['project']['blueprintPendingCount'],4)
  calls=self.engine.invoke_ai_director_chat.call_count;self.advance('b');self.assertEqual(calls,self.engine.invoke_ai_director_chat.call_count)
  p=self.advance('c');self.assertEqual(p['project']['blueprintPendingCount'],8)
  self.assertEqual(p['project']['events'][-1]['status'],'pending')
  state=robot.load(self.store,self.actor,p['project']['sessionId']);self.assertEqual(len(state['sourceSlots']),34)
  self.engine.start_ai_image_job.assert_not_called()
 def test_final_provider_uses_exact_robot_ticket_and_original_files(self):
  from sku_board import prompt_agent
  self.setup_binding();self.advance('1');self.advance('2');p=self.advance('3');row=p['suitePages'][0];sid=p['project']['sessionId']
  q={'sessionId':sid,'page':1,'specHash':row['robotSpecHash'],'requestId':'render','model':'gpt-image-2.5-sunburst','quality':'medium','nodeId':'node-fixture'}
  robot.accept(self.store,self.actor,q);robot.render(self.engine,self.store,self.actor,q)
  _,fields,actor,files=self.engine.start_ai_image_job.call_args.args
  self.assertEqual(fields['prompt'],row['modelPrompt']);self.assertEqual(fields['nodeId'],'node-fixture')
  self.assertEqual(files['reference0'].file.read(),self.images[0][1])
  ticket=prompt_agent.verify_ticket(self.store,self.actor,fields,row['modelPrompt'],self.images)
  self.assertEqual(ticket['sessionId'],sid)
 def test_actual_main_panel_is_connected_before_legacy_planner(self):
  app=(Path(__file__).resolve().parents[1]/'static/app.js').read_text(encoding='utf-8')
  code=app[app.index('async function prepareAiImageSuitePlan('):]
  self.assertIn('RobotSuiteBridge.plan',code.split('async function aiImageSuiteStyleAnchorFile')[0])
 def test_cancel_before_job_creation_is_known_and_not_recharged(self):
  self.setup_binding();self.advance('1');self.advance('2');p=self.advance('3');row=p['suitePages'][0]
  q={'sessionId':p['project']['sessionId'],'page':1,'specHash':row['robotSpecHash'],'requestId':'cancelled-render'}
  robot.accept(self.store,self.actor,q)
  self.engine.start_ai_image_job.return_value={'ok':True,'cancelled':True,'pending':False}
  self.assertTrue(robot.render(self.engine,self.store,self.actor,q)['cancelled'])
  self.assertTrue(robot.render(self.engine,self.store,self.actor,q)['cancelled'])
  self.assertEqual(self.engine.start_ai_image_job.call_count,1)

if __name__=='__main__':unittest.main()
