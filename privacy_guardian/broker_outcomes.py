"""Profile-scoped evidence after directly linked completion claims."""
from collections import defaultdict
from math import sqrt
from .listing_verification import followup_rows

def rank(rows):
    groups=defaultdict(lambda:[0,0,0,0])
    for row in rows:
        state=row['status']
        if state=='correlation_unavailable':continue
        counts=groups[row['broker']]
        counts[0]+=1
        if state=='repeated_operator_observed_absence':counts[1]+=1
        elif state=='single_operator_observed_absence':counts[2]+=1
        elif state=='presence_observed_after_claim':counts[3]+=1
    result=[]
    for broker,(n,repeat,single,present) in groups.items():
        # Wilson lower bound penalizes small samples. This ranks local evidence only.
        p=repeat/n;z=1.96
        lower=(p+z*z/(2*n)-z*sqrt((p*(1-p)+z*z/(4*n))/n))/(1+z*z/n)
        result.append((lower,(broker,n,repeat,single,present,n-repeat-single-present,f'{p:.0%}')))
    return [item for _,item in sorted(result,key=lambda pair:(-pair[0],-pair[1][1],pair[1][0]))]

def outcomes(core,vault,profile):
    return rank(followup_rows(core.root,vault,core.registry,core.delivery,profile))
