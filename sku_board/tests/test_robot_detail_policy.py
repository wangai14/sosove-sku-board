from copy import deepcopy
import json
import unittest
from sku_board import design_robot as robot, robot_detail_policy as policy
from sku_board.tests import test_design_robot as fixtures


class DetailPolicyTests(unittest.TestCase):
    def test_structured_exclusions_do_not_select_or_require_other_sku_uploads(self):
        state=self.state()
        state['analysis']['skuVariants']=[{'id':'check','status':'observed','sourceIndexes':[2]}]
        row={**fixtures.page(1),'kind':'editorial','hasHuman':False,'variantIds':['check'],
             'imagePrompt':'Create the garment from Image 2.',
             'visualMechanism':{'demonstration':'Show Image 2 seam',
                                'avoid':['Do not add Image 1 or Image 6 colorways']}}
        refs,_=policy.compile_references(state,row,{'productReferenceIndexes':[2]})
        self.assertEqual([r['sourceIndex'] for r in refs],[2])
        rendered=policy.renderer_contract({'visualMechanism':row['visualMechanism']},refs)
        self.assertEqual(rendered['visualMechanism']['demonstration'],'Show Image 1 seam')
        self.assertIn('Do not add',rendered['visualMechanism']['avoid'][0])
        self.assertNotIn('Image 6',rendered['visualMechanism']['avoid'][0])
        row['visualMechanism']['demonstration']='Show Image 6 seam'
        with self.assertRaisesRegex(ValueError,'参考图引用与逐页用途冲突'):
            policy.compile_references(state,row,{'productReferenceIndexes':[2]})

    def state(self):
        a=fixtures.analysis()
        a['images']=[{**deepcopy(a['images'][0]),'index':n,'role':r} for n,r in [(1,'product'),(2,'detail'),(3,'person'),(4,'person'),(5,'usage'),(6,'detail')]]
        return {'analysis':a,'references':[{'index':n,'role':'auto','hash':str(n)} for n in range(1,7)],
                'requirements':'日系通勤裤，成分以标签为准','mainCount':20,'detailCount':14,'totalCount':34}

    def test_14_and_20_detail_chapters_end_with_real_decision_support(self):
        for count in (14,20):
            state={**self.state(),'detailCount':count,'totalCount':20+count}
            slots=policy.detail_slots(state)
            self.assertEqual([s['page'] for s in slots],list(range(21,21+count)))
            tail=' '.join(s['name']+' '+s['guide'] for s in slots[-4:])
            self.assertIn('尺码',tail);self.assertIn('洗护',tail)
            self.assertIn('缺少',tail);self.assertNotIn('生活方式场景 3',tail)

    def test_automatic_wearing_photo_is_usage_but_explicit_identity_stays_person(self):
        row={'role':'person','containsTargetProduct':True}
        self.assertEqual(policy.analysis_role('auto',row),'usage')
        self.assertEqual(policy.analysis_role('person',row),'person')
        self.assertEqual(policy.analysis_role('auto',{'role':'person'}),'person')

    def test_macro_has_only_required_sources_and_renderer_numbers_are_contiguous(self):
        state=self.state();row={**fixtures.page(1),'hasHuman':False,'kind':'editorial'}
        row['imagePrompt']='Create a macro of the seam from Image 6. Preserve Image 1 garment. Exact text 自然な一着 日常に.'
        refs,prompt=policy.compile_references(state,row,{'productReferenceIndexes':[1,6]})
        self.assertEqual([(r['index'],r['sourceIndex'],r['role']) for r in refs],[(1,1,'product'),(2,6,'detail')])
        self.assertIn('Image 2',prompt);self.assertNotIn('Image 6',prompt)
        self.assertFalse(any(r['role']=='person' for r in refs))

    def test_source_remapping_preserves_literal_copy_and_page_titles(self):
        state=self.state();row={**fixtures.page(1),'kind':'editorial','hasHuman':False,'headline':'图6','labels':[]}
        row['imagePrompt']='Create macro from Image 6 with printed headline "图6".'
        refs,prompt=policy.compile_references(state,row,{'productReferenceIndexes':[1,6]})
        self.assertIn('from Image 2',prompt);self.assertIn('"图6"',prompt)
        contract=policy.renderer_contract({'title':'主图21','headline':'图6','labels':['图6'],'mustPreserve':['Image 6 seam']},refs)
        self.assertEqual(contract['title'],'主图21');self.assertEqual(contract['headline'],'图6')
        self.assertEqual(contract['mustPreserve'],['Image 2 seam'])

    def test_identity_source_cannot_be_declared_as_garment_and_unselected_refs_rejected(self):
        state=self.state();row={**fixtures.page(1),'kind':'editorial'}
        with self.assertRaisesRegex(ValueError,'商品依据'):
            policy.compile_references(state,row,{'productReferenceIndexes':[1,3]})
        row['imagePrompt']+=' Garment from Image 4.'
        with self.assertRaisesRegex(ValueError,'参考图'):
            policy.compile_references(state,row,{'productReferenceIndexes':[1],'personReferenceIndex':3})

    def test_person_citation_in_english_cannot_define_trousers(self):
        state=self.state();row={**fixtures.page(1),'kind':'editorial'}
        row['imagePrompt']='Create the exact trousers from Image 3 with face from Image 3. Exact copy 自然な一着 日常に.'
        with self.assertRaisesRegex(ValueError,'商品依据'):
            policy.compile_references(state,row,{'productReferenceIndexes':[1],'personReferenceIndex':3})
        row['imagePrompt']='Create trousers from Image 1 on the woman from Image 3. Exact copy 自然な一着 日常に.'
        policy.compile_references(state,row,{'productReferenceIndexes':[1],'personReferenceIndex':3})

    def test_sources_at_most_one_identity_and_anchor_always_included(self):
        refs,_=policy.compile_references(self.state(),{**fixtures.page(1),'kind':'editorial'},{})
        self.assertEqual(sum(r['role']=='person' for r in refs),1)
        self.assertTrue(any(r['sourceIndex']==1 for r in refs))

    def test_unsupported_numbers_and_fake_real_staff_are_per_page_errors(self):
        state=self.state()
        with self.assertRaisesRegex(ValueError,'95%'):policy.validate_claims(state,{'headline':'シワ復元率95%以上','labels':[]})
        with self.assertRaisesRegex(ValueError,'试穿'):policy.validate_claims(state,{'headline':'スタッフリアル試着レポート','labels':['Staff A 155cm']})
        state['analysis']['images'][1]['textInventory']=['綿51% リヨセル49%']
        policy.validate_claims(state,{'headline':'綿51% × リヨセル49%','labels':[]})
        state['requirements']+=' 显瘦3kg'
        state['analysis']['unknowns'].append('3kg缺少实测，待确认')
        with self.assertRaisesRegex(ValueError,'待确认'):policy.validate_claims(state,{'headline':'マイナス3kg見え','labels':[]})
        state['requirements']+=' 洗濯3回後も形を保持'
        policy.validate_claims(state,{'headline':'洗濯3回後も形を保持','labels':[]})

    def test_cjk_market_titles_must_use_target_language(self):
        state=self.state();state['language']='Japanese'
        with self.assertRaisesRegex(ValueError,'主标题只有英文'):policy.validate_claims(state,{'headline':'COLOR VARIATIONS','labels':[]})
        with self.assertRaisesRegex(ValueError,'副标题只有英文'):
            policy.validate_claims(state,{'headline':'選べる配色','subtitle':'Daily wear for every scene','labels':[]})
        for ok in ('ふんわり広がるAライン','COLOR VARIATIONS ／ 選べる配色','No.5','大人のドッキング'):
            policy.validate_claims(state,{'headline':ok,'labels':['NEW ARRIVAL']})
        state['language']='English'
        policy.validate_claims(state,{'headline':'COLOR VARIATIONS','labels':[]})

    def test_review_reports_real_patterns_not_claimed_visual_quality(self):
        state=self.state();board=fixtures.board(14)
        for row in board['pages']:row.update(section='detail',effects='none',layout='左图右文')
        warnings=policy.review(state,board)['warnings']
        self.assertTrue(any('图解' in w['reason'] for w in warnings))
        self.assertTrue(any('尺码' in w['reason'] for w in warnings))
        self.assertTrue(any('构图' in w['reason'] for w in warnings))


class DetailIntegrationTests(fixtures.DesignRobotTests):
    def test_writer_receives_decision_and_source_policy_without_image_calls(self):
        self.turn()
        ctx=json.loads(self.engine.invoke_ai_director_chat.call_args.args[1][1]['content'][0]['text'])
        self.assertIn('detailDesignPolicy',ctx)
        self.assertIn('pageReferencePlans',ctx)
        self.engine.start_ai_image_job.assert_not_called()

    def test_new_prompt_uses_selected_original_bytes_in_ticket_order(self):
        from sku_board import prompt_agent
        self.images=[('p.png',b'product','image/png'),('face.png',b'face','image/png'),('detail.png',b'detail','image/png')]
        self.project=robot.create(self.store,self.actor,{'requestId':'subset','mainCount':2,'detailCount':1,
            'referenceBindings':[{'index':1,'role':'product'},{'index':2,'role':'person'},{'index':3,'role':'detail'}]},self.images)
        a=fixtures.analysis();a['images']=[{**deepcopy(a['images'][0]),'index':n,'role':r} for n,r in [(1,'product'),(2,'person'),(3,'detail')]]
        b=fixtures.board();b['pages'][0]['hasHuman']=False
        raw=fixtures.page(1);raw.update(hasHuman=False,productReferenceIndexes=[1,3])
        raw['imagePrompt']+=' Macro from Image 3.'
        self.answers=[a,b,{'pages':[raw]}]
        result=self.turn(numbers=[1]);row=result['pages'][0]
        self.assertEqual([r['sourceIndex'] for r in row['referenceRoles']],[1,3])
        self.assertIn('Image 2: Visible local construction/texture only',row['resolvedPrompt'])
        q={'sessionId':result['sessionId'],'page':1,'specHash':row['specHash'],'requestId':'subset-render'}
        robot.accept(self.store,self.actor,q);robot.render(self.engine,self.store,self.actor,q)
        _,fields,_,files=self.engine.start_ai_image_job.call_args.args
        actual=[(f.filename,f.file.read(),'image/png') for f in files.values()]
        self.assertEqual([a[1] for a in actual],[b'product',b'detail'])
        prompt_agent.verify_ticket(self.store,self.actor,fields,row['resolvedPrompt'],actual)
        with self.assertRaises(ValueError):prompt_agent.verify_ticket(self.store,self.actor,fields,row['resolvedPrompt'],list(reversed(actual)))

    def test_legacy_signed_page_retains_all_original_files_and_is_not_migrated_on_read(self):
        self.images=[('p.png',b'product','image/png'),('face.png',b'face','image/png')]
        self.project=robot.create(self.store,self.actor,{'requestId':'legacy-sources','mainCount':2,'detailCount':1},self.images)
        a=fixtures.analysis();a['images'].append({**deepcopy(a['images'][0]),'index':2,'role':'person'})
        self.answers=[a,fixtures.board(),{'pages':[fixtures.page(1)]}]
        result=self.turn(numbers=[1]);state=robot.load(self.store,self.actor,result['sessionId'])
        row=state['pages']['1'];row.pop('referenceMapVersion',None)
        row['referenceRoles']=[{'index':1,'role':'product'},{'index':2,'role':'person'}]
        row['specHash']=robot.digest(row);robot.save(self.store,self.actor,state)
        before=deepcopy(state);robot.read(self.store,self.actor,result['sessionId'])
        self.assertEqual(robot.load(self.store,self.actor,result['sessionId']),before)
        q={'sessionId':result['sessionId'],'page':1,'specHash':row['specHash'],'requestId':'legacy-render'}
        robot.accept(self.store,self.actor,q);robot.render(self.engine,self.store,self.actor,q)
        self.assertEqual([f.file.read() for f in self.engine.start_ai_image_job.call_args.args[3].values()],[b'product',b'face'])

    def test_high_resolution_sources_are_numbered_and_selected_for_the_page(self):
        state={**DetailPolicyTests().state(),'sessionId':self.project['sessionId'],'name':'fixture','market':'JP','language':'Japanese','size':'1500x2000'}
        outline={**fixtures.page(1),'hasHuman':False,'evidence':'Image 6 seam'}
        plan=policy.page_reference_plan(state,outline)
        self.assertIn(6,plan['preferredOriginalSources']);self.assertNotIn(3,plan['preferredOriginalSources'])
        seen=[];self.engine.ai_director_reference_data_url=lambda image:seen.append(image[0]) or 'data:image/png;base64,FIXTURE'
        self.answers=[{'reply':'done'}]
        from unittest.mock import patch
        with patch.object(robot,'reference',side_effect=lambda store,actor,sid,n:(str(n)+'.png',b'x','image/png')):
            robot.invoke(self.engine,self.store,self.actor,state,'write_page_prompts',{'pageReferencePlans':{'1':plan}},robot.PAGE_SCHEMA,True)
        content=self.engine.invoke_ai_director_chat.call_args.args[1][1]['content']
        self.assertTrue(any('Original Image 6:' in c.get('text','') for c in content))
        self.assertIn('6.png',seen)


if __name__=='__main__':unittest.main()
