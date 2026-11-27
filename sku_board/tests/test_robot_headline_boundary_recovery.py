import unittest
from copy import deepcopy
from sku_board import robot_prompt_recipe as recipe
class HeadlineBoundaryRecoveryTests(unittest.TestCase):
 def test_restore_omitted_separator_at_line_boundary_verbatim(self):
  raw={'headlineLines':['杢調の豊かな風合い','仕立てが引き立つ表情']};before=deepcopy(raw)
  r=recipe.clean_composition(raw,'杢調の豊かな風合い、仕立てが引き立つ表情','editorial')
  self.assertEqual(r['headlineLines'],['杢調の豊かな風合い、','仕立てが引き立つ表情']);self.assertEqual(raw,before)
 def test_preserve_english_word_spacing(self):
  r=recipe.clean_composition({'headlineLines':['Natural drape','Every day']},'Natural drape, Every day','editorial')
  self.assertEqual(r['headlineLines'],['Natural drape,','Every day'])
 def test_words_and_numeric_symbols_are_not_guessed(self):
  for headline,lines in [('正しい商品',['違う','商品']),('価格は-10',['価格は','10'])]:
   with self.subTest(headline=headline):
    with self.assertRaises(ValueError):recipe.clean_composition({'headlineLines':lines},headline,'editorial')
 def test_white_product_still_has_no_copy(self):
  with self.assertRaises(ValueError):recipe.clean_composition({'headlineLines':['商品']},'商品','white')
class QuotedHeadlineRecoveryTests(unittest.TestCase):
 def test_saved_lines_quoted_with_and_are_canonicalized(self):
  row={'headline':'風合い、日常に','composition':{'headlineLines':['風合い、','日常に']}}
  draft='Exact Japanese typography: Headline lines: "風合い、" and "日常に"; natural light.'
  fixed=recipe.normalize_headline(draft,row)
  self.assertIn('風合い、日常に',fixed);self.assertIn('natural light',fixed)
 def test_unapproved_extra_punctuation_is_not_accepted(self):
  row={'headline':'風合い、日常に','composition':{'headlineLines':['風合い、','日常に']}}
  draft='Headline lines: "風合い、！" and "日常に"'
  self.assertEqual(recipe.normalize_headline(draft,row),draft)

if __name__=='__main__':unittest.main()
