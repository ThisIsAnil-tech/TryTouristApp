import math

def classification(y_true, y_pred):
    n = len(y_true)
    if n == 0: return {}
    labels = sorted(set(y_true) | set(y_pred))
    total_tp=total_fp=total_fn=0
    for label in labels:
        tp=sum(1 for a,b in zip(y_true,y_pred) if a==label and b==label)
        fp=sum(1 for a,b in zip(y_true,y_pred) if a!=label and b==label)
        fn=sum(1 for a,b in zip(y_true,y_pred) if a==label and b!=label)
        total_tp+=tp; total_fp+=fp; total_fn+=fn
    precision=total_tp/(total_tp+total_fp) if total_tp+total_fp else 0
    recall=total_tp/(total_tp+total_fn) if total_tp+total_fn else 0
    f1=2*precision*recall/(precision+recall) if precision+recall else 0
    accuracy=sum(a==b for a,b in zip(y_true,y_pred))/n
    return {'accuracy': round(accuracy,6),'precision':round(precision,6),'recall':round(recall,6),'f1':round(f1,6)}

def mae(actual, predicted): return sum(abs(a-b) for a,b in zip(actual,predicted))/len(actual) if actual else 0

def rmse(actual, predicted): return math.sqrt(sum((a-b)**2 for a,b in zip(actual,predicted))/len(actual)) if actual else 0

def binary_pr(y_true, y_pred): return classification(y_true, y_pred)
