from copy import deepcopy
import unittest

from sku_board import robot_quality_review as quality


def fixture():
    images=[{'index':i,'role':role,'observations':[fact],'textInventory':[]}
            for i,role,fact in [(1,'product','OTHER_SKU_ONLY'),(2,'product','灰色主身'),
                (3,'detail','背面口袋'),(4,'usage','全身轮廓'),(5,'detail','前腰单扣位置'),
                (6,'person','PINK_OUTFIT_NOT_GARMENT'),(7,'styleset','LAYOUT_NOT_GARMENT')]]
    s={'analysis':{'images':images,'skuVariants':[
        {'id':'black','name':'黑色','status':'observed','sourceIndexes':[1],'trim':'纯黑'},
        {'id':'gray','name':'灰色','status':'observed','sourceIndexes':[2,3,4,5],'trim':'浅腰边'}]},
        'references':[{'index':i,'role':'auto'} for i in range(1,8)]}
    p={'page':1,'kind':'editorial','variantIds':['gray'],'hasHuman':True,
        'headline':'自然な一着','subtitle':'毎日の着こなしに','labels':['腰まわり'],
        'sellingModules':[],'evidence':'Image 5 前腰单扣',
        'sellingPoints':['原图5可见单扣'],'scene':'腰部近景','effects':'无','layout':'大特写',
        'referenceRoles':[{'sourceIndex':i,'role':images[i-1]['role']} for i in range(2,8)]}
    return s,p


class QualityContractTests(unittest.TestCase):
    def test_selected_sku_and_relevant_detail_are_authority_not_person_or_style(self):
        s,p=fixture();before=deepcopy((s,p));c=quality.build(s,p)
        originals=[r['originalSourceIndex'] for r in c['productSources']]
        self.assertIn(5,originals);self.assertLessEqual(len(originals),4)
        self.assertNotIn(1,originals);self.assertNotIn(6,originals);self.assertNotIn(7,originals)
        self.assertEqual(c['identitySourceIndex'],6)
        self.assertEqual(c['expectedCopy'],['自然な一着','毎日の着こなしに','腰まわり'])
        self.assertEqual(len(c['checks']),11)
        self.assertEqual((s,p),before)

    def test_multi_color_selection_covers_each_variant_before_supplementary_views(self):
        s,p=fixture();p['variantIds']=['black','gray'];p['referenceRoles'].insert(0,{'sourceIndex':1,'role':'product'})
        c=quality.build(s,p)
        self.assertTrue({1,5}.issubset({v['originalSourceIndex'] for v in c['productSources']}))
        p['variantIds']=['gray']
        with self.assertRaisesRegex(ValueError,'来源'):quality.build(s,p)

    def test_legacy_response_never_becomes_a_pass_and_copy_stays_exact(self):
        s,p=fixture();c=quality.build(s,p)
        result=quality.assess({'summary':'看上去清楚','issues':[]},c,[],{1,2,3})
        self.assertEqual(result['overall'],'not_assessed')
        self.assertTrue(result['humanVerificationRequired'])
        self.assertTrue(all(v['status']=='not_assessed' for v in result['checks']))
        self.assertEqual(result['expectedCopy'],c['expectedCopy'])

    def test_unknown_evidence_and_contradictory_no_issue_are_not_silently_accepted(self):
        s,p=fixture();c=quality.build(s,p)
        issue={'number':1,'category':'sku','severity':'high'}
        raw={'qualityChecks':[{'id':'sku','status':'no_issue_observed','observation':'有差异',
                              'evidenceImages':[1,2],'issueNumbers':[1]}]}
        result=quality.assess(raw,c,[issue],{1,2})
        self.assertEqual(result['checks'][0]['status'],'issue_found')
        self.assertEqual(result['overall'],'needs_attention')
        self.assertEqual(result['groups'][0]['status'],'needs_attention')
        raw['qualityChecks'][0]['evidenceImages']=[99]
        with self.assertRaises(ValueError):quality.assess(raw,c,[issue],{1,2})

    def test_no_human_is_not_applicable_and_missing_evidence_stays_visible(self):
        s,p=fixture();p['hasHuman']=False;c=quality.build(s,p)
        raw={'qualityChecks':[{'id':r['id'],'status':'needs_evidence' if r['id']=='fabric' else 'no_issue_observed',
                             'observation':'依据有限','evidenceImages':[1],'issueNumbers':[]} for r in c['checks']]}
        result=quality.assess(raw,c,[],{1})
        self.assertEqual(result['overall'],'evidence_pending')
        self.assertTrue(all(v['status']=='not_applicable' for v in result['checks'] if v['group']=='human'))
        self.assertEqual(c['identitySourceIndex'],0)

    def test_product_no_issue_needs_target_and_garment_evidence_not_identity_clothes(self):
        s,p=fixture();c=quality.build(s,p)
        raw={'qualityChecks':[{'id':'construction','status':'no_issue_observed','observation':'仅看人物衣服',
                              'evidenceImages':[1,3],'issueNumbers':[]}]}
        report=quality.assess(raw,c,[],{1:'target',2:'detail',3:'person'})
        self.assertEqual(next(r for r in report['checks'] if r['id']=='construction')['status'],'needs_evidence')
        raw['qualityChecks'][0]['evidenceImages']=[2]
        report=quality.assess(raw,c,[],{1:'target',2:'detail',3:'person'})
        self.assertEqual(next(r for r in report['checks'] if r['id']=='construction')['status'],'not_assessed')

    def test_complete_checks_remain_model_observations_not_human_approval(self):
        s,p=fixture();c=quality.build(s,p)
        raw={'qualityChecks':[{'id':r['id'],'status':'no_issue_observed','observation':'画面可辨认，未见明确偏差',
            'evidenceImages':[1,2],'issueNumbers':[]} for r in c['checks']],
            'observedText':c['expectedCopy'],'score':100,'humanApproved':True}
        result=quality.assess(raw,c,[],{1:'target',2:'detail'})
        self.assertEqual(result['overall'],'no_issue_observed');self.assertTrue(result['humanVerificationRequired'])
        self.assertNotIn('score',result);self.assertNotIn('humanApproved',result)

    def test_invalid_or_duplicate_check_fields_and_issue_links_are_rejected(self):
        s,p=fixture();c=quality.build(s,p)
        valid={'id':'sku','status':'needs_evidence','observation':'待核对','evidenceImages':[1],'issueNumbers':[]}
        for value in ('not-array',[valid,valid],[{**valid,'id':'new-check'}],[{**valid,'status':'passed'}],
                      [{**valid,'issueNumbers':[8]}],[{**valid,'evidenceImages':[True]}]):
            with self.subTest(value=value),self.assertRaises(ValueError):
                quality.assess({'qualityChecks':value},c,[],{1:'target'})

    def test_more_variants_than_attachment_budget_stay_explicitly_partial(self):
        s,p=fixture();p['hasHuman']=False
        s['analysis']['images']=[{'index':i,'role':'product','observations':[f'配色{i}'],'textInventory':[]} for i in range(1,6)]
        s['analysis']['skuVariants']=[{'id':f'c{i}','name':f'配色{i}','status':'observed','sourceIndexes':[i],'trim':''} for i in range(1,6)]
        p.update(variantIds=[v['id'] for v in s['analysis']['skuVariants']],evidence='Image 1配色',sellingPoints=['各色原图可见轮廓'],
                 referenceRoles=[{'sourceIndex':i,'role':'product'} for i in range(1,6)])
        c=quality.build(s,p);self.assertEqual(c['unrepresentedVariantIds'],['c5'])
        raw={'qualityChecks':[{'id':r['id'],'status':'no_issue_observed','observation':'可见部分未见明确偏差',
             'evidenceImages':[1,2],'issueNumbers':[]} for r in c['checks']]}
        result=quality.assess(raw,c,[],{1:'target',2:'product'})
        self.assertEqual(result['overall'],'evidence_pending')
        self.assertEqual(result['groups'][0]['status'],'evidence_pending')


if __name__=='__main__':unittest.main()
