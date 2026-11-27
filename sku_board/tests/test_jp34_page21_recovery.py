"""Regression for a real saved page-21 'hero' map rejection."""
from copy import deepcopy
import json
import unittest
from sku_board import jp25_continuous as author, jp25_suite_direction as direction


def row():
    return {'page':21,'visualForm':'hero',
        'composition':'Detail opening hero with poised 40yo Japanese model standing in warm boutique interior, wearing rich chocolate brown barrel trousers.',
        'headlineIdea':'洗練された空間に映える、立体美脚シルエット'}


class Page21RecoveryTests(unittest.TestCase):
    def test_hero_alias_keeps_the_actual_model_authored_composition_and_copy(self):
        raw=row(); original=deepcopy(raw)
        result=direction.normalize([raw],[21])['21']
        self.assertEqual(result['visualForm'],'editorial')
        self.assertEqual(result['composition'],original['composition'])
        self.assertEqual(result['headlineIdea'],original['headlineIdea'])
        self.assertEqual(raw,original)

    def test_saved_map_recovers_21_without_touching_other_33_or_calling_model(self):
        saved={str(n):{'page':n,'visualForm':'editorial','composition':f'Independent arrangement {n}.',
               'headlineIdea':''} for n in range(1,35) if n!=21}
        draft={'pageDirections':deepcopy(saved),'messages':[
            {'role':'assistant','content':json.dumps({'pageDirections':[row()]},ensure_ascii=False)}]}
        author._ensure_suite_directions(draft,{n:{'page':n} for n in range(1,35)},
            lambda _messages:self.fail('Already authored page must not require another model call'))
        self.assertEqual(len(draft['pageDirections']),34)
        for n,r in saved.items():self.assertEqual(draft['pageDirections'][n],r)

    def test_alias_does_not_accept_genuinely_missing_or_invalid_content(self):
        self.assertEqual(direction.normalize([{**row(),'composition':''}],[21],allow_partial=True),{})
        self.assertEqual(direction.normalize([{**row(),'visualForm':'closing'}],[21],allow_partial=True),{})
        self.assertEqual(direction.normalize([], [21],allow_partial=True),{})


if __name__=='__main__':unittest.main()
