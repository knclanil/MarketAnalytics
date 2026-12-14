import os
import pandas as pd

def validate(frame, isin):
    if frame.duplicated(['isin','scope','period_end','frequency']).any():raise ValueError('Duplicate scoped financial period')
    if isin!='ALL':
        x=frame[(frame['isin']==isin)&(frame.scope=='CONSOLIDATED')&(frame.frequency=='annual')]
        if not x.revenue.notna().any():raise ValueError(f'{isin}: no unambiguous consolidated annual revenue; inspect NSE conflicts and evidence artifacts')

if __name__=='__main__':
    from pathlib import Path
    path=Path('investment-output/history-India-NSE.parquet')
    if path.stat().st_size>=95*1024**2:raise ValueError('Scoped history exceeds safe GitHub file size')
    validate(pd.read_parquet(path),os.getenv('RECOVERY_ISIN','ALL'))
