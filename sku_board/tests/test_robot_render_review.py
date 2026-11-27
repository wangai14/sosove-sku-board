from copy import deepcopy
from io import BytesIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from PIL import Image
from sku_board import design_robot as core, robot_render_review as review
from sku_board.tests import test_design_robot as fixtures


def png():
    out=BytesIO();Image.new('RGB',(64,48),'white').save(out,format='PNG');return out.getvalue()


class RenderReviewTests(fixtures.DesignRobotTests):
    def prepare_result(self):
        result=self.turn(numbers=[1]);row=result['pages'][0]
        state=core.load(self.store,self.actor,result['sessionId']);state['size']='64x48'
        state['renders']['known']={'requestId':'known','page':1,'jobId':'AIJ-OWNED','specHash':row['specHash'],'promptHash':row['promptHash']}
        core.save(self.store,self.actor,state)
        self.engine.get_ai_image_job=Mock(return_value={'ok':True,'pending':False,'status':'success','updatedAt':'2026-10-23T12:00:00+08:00','materials':[{
            'id':'AI-0123456789','promptAgentSessionId':state['sessionId'],'promptAgentPage':1,
            'promptAgentSpecHash':row['specHash'],'promptAgentPromptHash':row['promptHash']}]})
        self.engine.read_ai_image_output=Mock(return_value=(png(),'image/png'))
        self.answers=[{'summary':'文字清楚，腰头需核对','issues':[{'category':'product','severity':'medium','box':[0.2,0.3,0.3,0.2],
            'title':'腰头结构待核对','observation':'局部纽扣间距与参考有差异','suggestion':'只修正腰头纽扣间距，保持人物与版式'}]}]
        return state

    def test_review_uses_owned_saved_result_and_never_generates(self):
        state=self.prepare_result();before=deepcopy(state['pages'])
        message=review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1]})
        self.assertIn('1',message);self.assertEqual(state['pages'],before)
        report=state['renderReviews'][-1]
        self.assertEqual(report['status'],'reviewed');self.assertEqual(report['jobId'],'AIJ-OWNED')
        self.assertEqual(report['issues'][0]['category'],'product');self.assertTrue(report['resultHash'])
        self.engine.get_ai_image_job.assert_called_with('AIJ-OWNED',self.actor)
        self.engine.start_ai_image_job.assert_not_called()
        calls=self.engine.invoke_ai_director_chat.call_count
        review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1]})
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count,calls,'Same result and source contract is cached')

    def test_mismatched_result_source_is_not_inspected(self):
        state=self.prepare_result();self.engine.get_ai_image_job.return_value['materials'][0]['promptAgentSpecHash']='wrong'
        calls=self.engine.invoke_ai_director_chat.call_count
        review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1]})
        self.assertEqual(state['renderReviews'][-1]['status'],'error')
        self.engine.read_ai_image_output.assert_not_called();self.assertEqual(self.engine.invoke_ai_director_chat.call_count,calls)
        self.engine.start_ai_image_job.assert_not_called()

    def test_pending_result_is_explicit_not_an_image_failure_or_regeneration(self):
        state=self.prepare_result();self.engine.get_ai_image_job.return_value={'ok':True,'pending':True,'status':'running'}
        review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1]})
        self.assertEqual(state['renderReviews'][-1]['status'],'pending')
        self.engine.read_ai_image_output.assert_not_called();self.engine.start_ai_image_job.assert_not_called()

    def test_invalid_boxes_keep_other_pages_and_mark_review_error(self):
        state=self.prepare_result();self.answers=[{'summary':'bad coordinates','issues':[{'category':'text','severity':'high','box':[0,0,2,1],
            'title':'x','observation':'x','suggestion':'x'}]}]
        review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1,2]})
        self.assertEqual(state['renderReviews'][-2]['status'],'error');self.assertEqual(state['renderReviews'][-1]['page'],2)
        self.assertTrue(state['pages']);self.engine.start_ai_image_job.assert_not_called()

    def test_expired_earlier_attempt_does_not_hide_new_readable_result(self):
        state=self.prepare_result();state['renders']['expired']={**state['renders']['known'],'jobId':'AIJ-EXPIRED'}
        good=self.engine.get_ai_image_job.return_value
        self.engine.get_ai_image_job.side_effect=lambda job,actor: (_ for _ in ()).throw(ValueError('expired')) if job=='AIJ-EXPIRED' else good
        review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1]})
        self.assertEqual(state['renderReviews'][-1]['status'],'reviewed');self.engine.start_ai_image_job.assert_not_called()
        ctx=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertEqual(ctx['referenceRoles'][0]['image'],1)
        self.assertIn('ONLY target',ctx['referenceRoles'][0]['purpose'])

    def test_turn_routes_review_without_replanning(self):
        state=self.prepare_result();self.project=core.public(state)
        result=self.turn('review_pages',numbers=[1],request='review-action',message='检查已生成第1页，给出局部建议，不生图')
        self.assertEqual(result['renderReviews'][-1]['status'],'reviewed')
        self.assertEqual(result['blueprintVersion'],state['blueprintVersion']);self.engine.start_ai_image_job.assert_not_called()

    def test_layered_checks_keep_legacy_response_honest_and_preserve_saved_pages(self):
        state=self.prepare_result();before=deepcopy((state['pages'],state['accepted'],state['renders']))
        review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1]})
        report=state['renderReviews'][-1]
        self.assertEqual(report['qualityReport']['overall'],'needs_attention')
        self.assertEqual(len(report['qualityReport']['checks']),11)
        self.assertTrue(report['qualityReport']['humanVerificationRequired'])
        self.assertEqual(before,(state['pages'],state['accepted'],state['renders']))
        ctx=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertEqual(ctx['productConsistencyContract']['expectedCopy'],['自然な一着','日常に'])
        self.assertIn('qualityChecks',ctx['outputSchema'])
        self.assertEqual(ctx['finishedImageRoles'][1]['role'],'product')
        self.engine.start_ai_image_job.assert_not_called()

    def test_review_cache_binds_expected_contract_as_well_as_result_bytes(self):
        state=self.prepare_result();review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1]})
        calls=self.engine.invoke_ai_director_chat.call_count
        state['pages']['1']['headline']='別の見出し'
        self.answers=[{'summary':'新しい文案を核对','issues':[]}]
        review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1]})
        self.assertEqual(self.engine.invoke_ai_director_chat.call_count,calls+1)
        self.assertIn('別の見出し',state['renderReviews'][-1]['qualityReport']['expectedCopy'])

    def test_detail_beyond_first_two_is_attached_and_foreign_sku_is_excluded(self):
        from sku_board import prompt_agent
        state=self.prepare_result();images=self.images+[(f'{i}.png',f'bytes{i}'.encode(),'image/png') for i in range(2,6)]
        state['references']=prompt_agent.manifest(images,None)
        state['uploadMeta']=[{'name':v[0],'mime':v[2]} for v in images]
        root=self.store.path.parent/'design_robot_uploads'/state['sessionId']
        for i,img in enumerate(images,1):(root/f'{i}.bin').write_bytes(img[1])
        base=deepcopy(state['analysis']['images'][0])
        state['analysis']['images']=[{**deepcopy(base),'index':i,'role':role,'observations':[fact]}
            for i,role,fact in [(1,'product','FOREIGN_SKU_ONLY'),(2,'product','灰色整体'),
                (3,'detail','后侧细节'),(4,'detail','前腰单扣'),(5,'person','身份参考')]]
        state['analysis']['skuVariants']=[{'id':'gray','name':'灰色','status':'observed','sourceIndexes':[2,3,4],'trim':'浅边'}]
        row=state['pages']['1'];row.update(variantIds=['gray'],evidence='Image 4前腰单扣',sellingPoints=['Image 4可见单扣'],
            referenceRoles=[{'sourceIndex':i,'index':i-1,'role':state['analysis']['images'][i-1]['role']} for i in range(2,6)])
        row['designContract']={k:deepcopy(row[k]) for k in ('page','headline','variantIds','sellingPoints','scene','referenceRoles')}
        core.save(self.store,self.actor,state)
        review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1]})
        ctx=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        sources=[r.get('originalSourceIndex') for r in ctx['finishedImageRoles']]
        self.assertIn(4,sources);self.assertNotIn(1,sources)
        self.assertNotIn('FOREIGN_SKU_ONLY',json.dumps(ctx['productConsistencyContract']))
        self.assertEqual(state['renderReviews'][-1]['status'],'reviewed')
        self.engine.start_ai_image_job.assert_not_called()

    def test_malformed_quality_report_keeps_valid_sibling_and_never_regenerates(self):
        state=self.prepare_result();self.project=core.public(state);self.answers=[]
        self.turn('write_page_prompts',numbers=[2],request='prepare-second')
        state=core.load(self.store,self.actor,self.project['sessionId'])
        second=state['pages']['2']
        state['renders']['second']={'page':2,'jobId':'AIJ-SECOND','specHash':second['specHash'],'promptHash':second['promptHash']}
        core.save(self.store,self.actor,state);before=deepcopy((state['pages'],state['accepted'],state['renders']))
        def job(job_id,actor):
            number=2 if job_id=='AIJ-SECOND' else 1;row=state['pages'][str(number)]
            return {'ok':True,'pending':False,'materials':[{'id':f'AI-output{number}',
                'promptAgentSessionId':state['sessionId'],'promptAgentPage':number,
                'promptAgentSpecHash':row['specHash'],'promptAgentPromptHash':row['promptHash']}]}
        self.engine.get_ai_image_job.side_effect=job
        self.answers=[{'summary':'字段异常','issues':[],'qualityChecks':'invalid'}, {'summary':'本页待人工复核','issues':[]}]
        review.inspect(self.engine,self.store,self.actor,state,{'pageNumbers':[1,2]})
        self.assertEqual([r['status'] for r in state['renderReviews'][-2:]],['error','reviewed'])
        self.assertEqual(state['renderReviews'][-1]['qualityReport']['overall'],'not_assessed')
        self.assertEqual(before,(state['pages'],state['accepted'],state['renders']))
        self.engine.start_ai_image_job.assert_not_called()


if __name__=='__main__':unittest.main()
