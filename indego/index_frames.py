"""5 Hz temporal sampling plan. No pixel copies, interpolation or inferred error timing."""
import gzip,csv,collections
from prepare import OUT,table

def main():
    by_clip=collections.defaultdict(list)
    for a in table(OUT/'actions.csv'):
        by_clip[a['clip_id']].append((float(a['start_s']),float(a['end_s']),a['step_index']))
    counts=collections.Counter()
    for split in ['train','validation','test']:
        with gzip.open(OUT/'splits'/(split+'_5hz.csv.gz'),'wt',encoding='utf8',newline='') as file:
            w=csv.writer(file)
            w.writerow(['clip_id','timestamp_ms','active_step_indices','status'])
            for row in table(OUT/'splits'/(split+'.csv')):
                k=row['clip_id']
                for ts in range(0,round(1000*float(row['duration_s'])),200):
                    steps=sorted(set(j for a,b,j in by_clip[k] if a<=ts/1000<b),key=int)
                    status='gap' if not steps else 'single' if len(steps)==1 else 'overlap'
                    w.writerow([k,ts,' '.join(steps),status])
                    counts[split,status]+=1
    print(counts)
if __name__=='__main__':main()
