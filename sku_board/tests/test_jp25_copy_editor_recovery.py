"""Exercise the production print editor with malformed upstream corrections."""
from copy import deepcopy
import json
import unittest
from sku_board import jp25_render
from sku_board.tests import test_jp25_direct_prompt as fixtures


class CopyEditorRecoveryTests(unittest.TestCase):
    def test_unprovided_old_text_is_retried_against_original_inventory(self):
        page=fixtures.DirectPromptTests().page()
        original=deepcopy(page['visualEnhancement'])
        calls=[]
        def invoke(messages):
            calls.append(messages)
            if len(calls)==1:
                return {'replacements':[{'page':page['page'],'old':'毎日、使いやすい','new':'毎日を、軽やかに'}]},3
            self.assertIn('毎日、使いやすく',str(messages))
            self.assertIn('毎日、使いやすい',str(messages))
            return {'replacements':[{'page':page['page'],'old':'毎日、使いやすく','new':'毎日を、軽やかに'}]},5
        result,key,edits,elapsed=jp25_render.review_copy([page],{},[original],invoke)
        self.assertEqual(len(calls),2)
        self.assertEqual(elapsed,8)
        self.assertEqual(result[0]['approvedCopy']['headline'],'毎日を、軽やかに')
        self.assertIn('毎日を、軽やかに',result[0]['imagePrompt'])
        self.assertEqual(original,page['visualEnhancement'])
        self.assertTrue(key)

    def test_retry_discards_all_edits_from_invalid_reply(self):
        page=fixtures.DirectPromptTests().page(); original=deepcopy(page['visualEnhancement']); calls=[]
        def invoke(messages):
            calls.append(messages)
            if len(calls)==1:
                return {'replacements':[
                    {'page':page['page'],'old':'毎日、使いやすく','new':'仮の修正'},
                    {'page':page['page'],'old':'存在しない文字','new':'別の修正'}]},1
            return {'replacements':[]},2
        result,_,edits,elapsed=jp25_render.review_copy([page],{},[original],invoke)
        self.assertEqual(result,[original]);self.assertEqual(edits,[]);self.assertEqual(elapsed,3)

    def test_model_only_edits_the_actual_inventory_not_production_prose(self):
        page=fixtures.DirectPromptTests().page(); visual=deepcopy(page['visualEnhancement'])
        visual['imagePrompt']+=' Only description marker: HIDDEN_PRODUCTION_MARKER.'
        pending={**page,'page':6};pending_visual={'companyPromptLayers':{}}
        def invoke(messages):
            text=messages[1]['content']
            self.assertNotIn('HIDDEN_PRODUCTION_MARKER',text)
            context=json.loads(text.split('\n',1)[1])
            self.assertEqual([p['page'] for p in context['pages']],[page['page']])
            return {'replacements':[]},1
        result,_,_,_=jp25_render.review_copy([page,pending],{},[visual,pending_visual],invoke)
        self.assertEqual(result,[visual,pending_visual])

    def test_independent_replacements_do_not_rewrite_newly_inserted_text(self):
        page=fixtures.DirectPromptTests().page(); visual=deepcopy(page['visualEnhancement'])
        edits=[{'page':page['page'],'old':'毎日、使いやすく','new':'75cmコード'},
               {'page':page['page'],'old':'75cmコード','new':'コード長さ'}]
        result,_,_,_=jp25_render.review_copy([page],{},[visual],lambda _:({'replacements':edits},1))
        self.assertEqual(result[0]['approvedCopy'],{'headline':'75cmコード','labels':['コード長さ']})
        self.assertIn('75cmコード',result[0]['imagePrompt'])
        self.assertIn('コード長さ',result[0]['imagePrompt'])

    def test_user_exact_headline_cannot_be_shortened_by_copy_editor(self):
        page=fixtures.DirectPromptTests().page();page['userAdjustments']={'headline':'毎日、使いやすく'}
        def invoke(_):return {'replacements':[{'page':page['page'],'old':'毎日、使いやすく','new':'毎日を、軽やかに'}]},1
        with self.assertRaisesRegex(ValueError,'用户指定'):
            jp25_render.review_copy([page],{},[page['visualEnhancement']],invoke)

    def test_repeated_unprovided_text_still_blocks_and_retry_is_bounded(self):
        page=fixtures.DirectPromptTests().page(); calls=[]
        def invoke(messages):
            calls.append(messages)
            return {'replacements':[{'page':page['page'],'old':'NOT_SUPPLIED','new':'訂正文'}]},1
        with self.assertRaisesRegex(ValueError,'未提供'):
            jp25_render.review_copy([page],{},[page['visualEnhancement']],invoke)
        self.assertEqual(len(calls),2)


if __name__=='__main__':unittest.main()
