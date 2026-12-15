import unittest
import pandas as pd
from frontend.financial_health_charts import grouped_bars

class GroupedBarsTest(unittest.TestCase):
    def test_grouping_order_missing_and_negative(self):
        w=pd.DataFrame({'FY26':[10,-2],'FY25':[float('nan'),4]},index=['A','B'])
        fig=grouped_bars(w,'Cash flow','₹ crore',['B','A'])
        self.assertEqual(fig.layout.barmode,'group')
        self.assertEqual(list(fig.data[0].x),['B','A'])
        self.assertEqual(list(fig.data[0].y),[4,None])
        self.assertEqual(list(fig.data[1].y),[-2,10])
        self.assertEqual(fig.data[0].name,'FY25')
        self.assertEqual(fig.data[1].name,'FY26')
        self.assertEqual(list(fig.layout.xaxis.categoryarray),['B','A'])
    def test_score_bounds(self):
        fig=grouped_bars(pd.DataFrame({'FY26':[8]},index=['A']),'F-score','points / 9',['A'],[0,9],0)
        self.assertEqual(list(fig.layout.yaxis.range),[0,9])
