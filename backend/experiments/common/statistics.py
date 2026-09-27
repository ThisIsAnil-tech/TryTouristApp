def mean(values): return sum(values)/len(values) if values else 0.0
def percentile(values, p):
    if not values: return 0.0
    s=sorted(values)
    i=(len(s)-1)*p/100
    lo=int(i); hi=min(lo+1,len(s)-1)
    return s[lo]+(s[hi]-s[lo])*(i-lo)
