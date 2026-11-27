from copy import deepcopy
import json
import unittest
from sku_board import design_robot as core, robot_visual_rhythm as rhythm
from sku_board.tests import test_design_robot as fixtures


class VisualRhythmTests(unittest.TestCase):
    def state(self):
        return {'totalCount':34,'mainCount':20,'detailCount':14,'analysis':fixtures.analysis(),
                'blueprint':{},'sourceSlots':[],'requirements':'日本服饰，保持商品原色'}

    def test_paraphrased_walking_scenes_are_flagged_without_discarding_pages(self):
        b=fixtures.board()
        for p,scene in zip(b['pages'],['她在现代艺术空间中向前迈步。','她在艺术画廊里步态舒展。','人物沿展厅空间缓步行走。']):
            p.update(scene=scene,action='迈步',shot='全身平视',layout='各自不同的排版'+str(p['page']))
        before=deepcopy(b)
        warnings=core.diversity_report(b)['warnings']
        self.assertTrue(any(w.get('code')=='scene_reuse' and w['pages']==[1,2,3] for w in warnings))
        self.assertEqual(b,before)

    def test_allocation_is_deterministic_varied_and_product_neutral(self):
        state=self.state();state['analysis']['productCategory']='top'
        first=rhythm.allocate(state);self.assertEqual(first,rhythm.allocate(state))
        rows=first['pages'];self.assertEqual(len(rows),34)
        self.assertGreaterEqual(len({r['layoutFamily'] for r in rows}),7)
        self.assertGreaterEqual(len({r['textPlacement'] for r in rows}),4)
        self.assertGreaterEqual(len({r['backgroundTreatment'] for r in rows}),4)
        self.assertNotIn('裤脚',json.dumps(rows,ensure_ascii=False))
        self.assertIn('用户明确',first['rules'][0])

    def test_non_adjacent_cafe_sitting_pair_is_visible_as_a_review_hint(self):
        b=fixtures.board();b['pages']=b['pages'][:2]
        for row,n in zip(b['pages'],[13,33]):
            row.update(page=n,scene='在咖啡馆里侧身坐于窗旁。',action='拿起杯子',shot='全身中景')
        self.assertTrue(any(w['pages']==[13,33] for w in rhythm.review(b)['warnings']))

    def test_white_slot_and_small_or_sixty_page_sets(self):
        state=self.state();state['sourceSlots']=[{'page':18,'kind':'white'}]
        row=rhythm.allocate(state)['pages'][17]
        self.assertEqual(row['layoutFamily'],'product_only');self.assertEqual(row['textPlacement'],'none')
        b=fixtures.board();b['pages']=[{**deepcopy(b['pages'][0]),'page':n,'kind':'white','hasHuman':False} for n in range(1,4)]
        self.assertFalse(any(w.get('code')=='scene_reuse' for w in rhythm.review(b)['warnings']))
        state.update(mainCount=60,detailCount=0,totalCount=60)
        self.assertEqual(len(rhythm.allocate(state)['pages']),60)
        state.update(mainCount=1,totalCount=1)
        self.assertEqual(len(rhythm.preview(state)['pages']),1)

    def test_model_selected_layout_is_retained_and_repetition_only_warns(self):
        state=self.state();state['totalCount']=3;state['mainCount']=2;state['detailCount']=1
        state['visualRhythmSnapshot']=rhythm.allocate(state)
        raw=fixtures.board();raw['pages'][0]['layoutFamily']='story_strip'
        cleaned=core.clean_board(raw,state)
        self.assertEqual(cleaned['pages'][0]['layoutFamily'],'story_strip')
        self.assertEqual(cleaned['pages'][0]['visualDesign']['layoutFamily'],'story_strip')
        raw['pages'][0].update(kind='white',headline='',labels=[],hasHuman=False,layoutFamily='')
        cleaned=core.clean_board(raw,state)
        self.assertEqual(cleaned['pages'][0]['visualDesign']['textPlacement'],'none')
        self.assertEqual(cleaned['pages'][0]['visualDesign']['layoutFamily'],'product_only')
        b={'pages':[{**deepcopy(cleaned['pages'][1]),'page':n,'layoutFamily':'hero_split'} for n in range(1,8)]}
        self.assertTrue(any(w['code']=='family_reuse' for w in rhythm.review(b)['warnings']))


class VisualRhythmIntegrationTests(fixtures.DesignRobotTests):
    def test_new_plan_and_actual_renderer_contract_carry_same_page_allocation(self):
        result=self.turn(numbers=[1])
        context=json.loads(self.engine.invoke_ai_director_chat.call_args_list[1].args[1][1]['content'][0]['text'])
        self.assertEqual(context['visualRhythm']['version'],rhythm.VERSION)
        self.assertEqual([r['page'] for r in context['visualRhythm']['pages']],[1,2,3])
        self.assertEqual(result['blueprint']['visualRhythmVersion'],rhythm.VERSION)
        outline=result['blueprint']['pages'][0];p=result['pages'][0]
        self.assertEqual(p['visualDesign'],outline['visualDesign'])
        self.assertEqual(p['designContract']['visualDesign'],outline['visualDesign'])
        self.assertIn(outline['visualDesign']['textPlacement'],p['resolvedPrompt'])
        self.engine.start_ai_image_job.assert_not_called()

    def test_partial_plan_pins_allocation_and_does_not_replan_completed_page(self):
        b=fixtures.board();b['pages']=b['pages'][:1];self.answers=[fixtures.analysis(),b]
        with self.assertRaises(ValueError):self.turn('plan_storyboard',numbers=[])
        state=core.load(self.store,self.actor,self.project['sessionId']);pinned=deepcopy(state['visualRhythmSnapshot'])
        first=deepcopy(state['storyboardProgress']['pages']['1'])
        b=fixtures.board();b['pages']=b['pages'][1:];self.answers=[b]
        result=self.turn('plan_storyboard',numbers=[])
        self.assertEqual(result['blueprint']['pages'][0],first)
        self.assertEqual(core.load(self.store,self.actor,self.project['sessionId'])['visualRhythmSnapshot'],pinned)
        self.assertEqual(len(result['blueprint']['pages']),3)

    def test_read_only_preview_never_changes_old_prompt_hashes_or_adoption(self):
        result=self.turn(numbers=[1]);state=core.load(self.store,self.actor,result['sessionId']);before=deepcopy(state)
        public=core.public(state)
        self.assertTrue(public['visualRhythmProposal']['pages']);self.assertEqual(state,before)
        self.assertEqual(public['pages'][0]['specHash'],result['pages'][0]['specHash'])

    def test_explicit_replan_archives_old_board_once_and_keeps_signed_prompts(self):
        original=self.turn(numbers=[1]);self.project=original
        before=deepcopy(core.load(self.store,self.actor,original['sessionId'])['pages'])
        self.turn('plan_storyboard',numbers=[],request='replan')
        saved=core.load(self.store,self.actor,original['sessionId'])
        self.assertEqual(saved['pages'],before)
        self.assertEqual(saved['blueprintArchives'][-1]['blueprint'],original['blueprint'])
        self.turn('plan_storyboard',numbers=[],request='replan')
        self.assertEqual(len(core.load(self.store,self.actor,original['sessionId'])['blueprintArchives']),1)

    def test_pre_upgrade_partial_resume_stays_legacy_until_a_new_replan(self):
        raw=fixtures.board();raw['pages']=raw['pages'][:1];self.answers=[fixtures.analysis(),raw]
        with self.assertRaises(ValueError):self.turn('plan_storyboard',numbers=[])
        saved=core.load(self.store,self.actor,self.project['sessionId'])
        saved.pop('visualRhythmSnapshot');saved['storyboardProgress'].pop('visualRhythmFingerprint')
        saved['storyboardProgress']['pages']['1'].pop('visualDesign')
        core.save(self.store,self.actor,saved)
        raw=fixtures.board();raw['pages']=raw['pages'][1:];self.answers=[raw]
        result=self.turn('plan_storyboard',numbers=[])
        self.assertNotIn('visualRhythmVersion',result['blueprint'])
        self.assertTrue(all('visualDesign' not in p for p in result['blueprint']['pages']))


if __name__=='__main__':unittest.main()
