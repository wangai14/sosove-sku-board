from copy import deepcopy
import unittest
from sku_board import design_robot as robot
from sku_board.tests.test_design_robot import board

class BoardGoalRecoveryTests(unittest.TestCase):
 def case(self):
  b=board();b['pages']=b['pages'][:1]
  b['pages'][0]['visualMechanism']={'buyerQuestion':'这条裤子的轮廓是什么样？','demonstration':'展示原图可见轮廓','frameStructure':'一幅整体图','readingPath':'标题到商品','avoid':[]}
  return b,{'totalCount':3,'mainCount':2}
 def test_missing_goal_reuses_exact_saved_buyer_question_without_mutation(self):
  b,s=self.case();b['pages'][0].pop('goal');before=deepcopy(b)
  p=robot.clean_board(b,s,[1])['pages'][0]
  self.assertEqual(p['goal'],b['pages'][0]['visualMechanism']['buyerQuestion']);self.assertEqual(b,before)
 def test_explicit_goal_is_preserved(self):
  b,s=self.case();b['pages'][0]['goal']='保留明确任务'
  self.assertEqual(robot.clean_board(b,s,[1])['pages'][0]['goal'],'保留明确任务')
 def test_missing_both_goal_fields_names_the_failed_page_field(self):
  b,s=self.case();b['pages'][0].pop('goal');b['pages'][0]['visualMechanism'].pop('buyerQuestion')
  with self.assertRaisesRegex(ValueError,'第1页.*goal'):robot.clean_board(b,s,[1])
 def test_object_goal_is_rejected_instead_of_replaced(self):
  b,s=self.case();b['pages'][0]['goal']={'text':'bad'}
  with self.assertRaisesRegex(ValueError,'第1页.*goal'):robot.clean_board(b,s,[1])

if __name__=='__main__':unittest.main()
