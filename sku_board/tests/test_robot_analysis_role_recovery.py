from copy import deepcopy
import unittest
from sku_board import design_robot as robot, robot_detail_policy as policy
from sku_board.tests.test_design_robot import analysis

class AnalysisRoleRecoveryTests(unittest.TestCase):
    def case(self, selected='auto', target=True):
        raw=analysis()
        raw['images'].append({**deepcopy(raw['images'][0]),'index':2,'role':'editorial','containsTargetProduct':target})
        raw['skuVariants']=[{'id':'brown','name':'ブラウン','status':'observed','sourceIndexes':[1,2]}]
        return raw,{'references':[{'index':1,'role':'product'},{'index':2,'role':selected}]}

    def test_actual_editorial_target_photo_normalizes_before_sku_validation(self):
        raw,state=self.case();before=deepcopy(raw)
        cleaned=robot.clean_analysis(raw,state)
        self.assertEqual(cleaned['images'][1]['role'],'usage')
        self.assertEqual(cleaned['skuVariants'][0]['sourceIndexes'],[1,2])
        self.assertEqual(raw,before)

    def test_source_roles_never_inherit_explicit_style_or_identity(self):
        for role in ['person','layout','styleset','scene']:
            with self.subTest(role=role):
                raw,state=self.case(role)
                self.assertEqual(policy.analysis_role(role,raw['images'][1]),role)
                with self.assertRaises(ValueError):robot.clean_analysis(raw,state)

    def test_editorial_without_target_confirmation_remains_non_authority(self):
        raw,state=self.case(target=False)
        with self.assertRaises(ValueError):robot.clean_analysis(raw,state)

    def test_error_identifies_variant_and_original_image_role(self):
        raw,state=self.case('person')
        with self.assertRaisesRegex(ValueError,r'brown.*Image 2.*person'):
            robot.clean_analysis(raw,state)

if __name__=='__main__':unittest.main()
