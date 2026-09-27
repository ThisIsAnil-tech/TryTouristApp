import numpy as np
from sklearn.metrics import confusion_matrix, precision_score, recall_score, f1_score, accuracy_score, mean_absolute_error, mean_squared_error

class ExperimentMetrics:
    @staticmethod
    def calculate_binary_classification(y_true, y_pred):
        """
        Calculates TP, TN, FP, FN, Precision, Recall, F1, Accuracy, and False Alarm Rate.
        """
        cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
        if cm.shape == (2, 2):
            tn, fp, fn, tp = cm.ravel()
        else:
            tn, fp, fn, tp = 0, 0, 0, 0 # Fallback for edge cases
            
        precision = precision_score(y_true, y_pred, zero_division=0)
        recall = recall_score(y_true, y_pred, zero_division=0)
        f1 = f1_score(y_true, y_pred, zero_division=0)
        accuracy = accuracy_score(y_true, y_pred)
        
        false_alarm_rate = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        
        return {
            "n_samples": len(y_true),
            "tp": int(tp),
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "precision": float(precision),
            "recall": float(recall),
            "f1": float(f1),
            "accuracy": float(accuracy),
            "false_alarm_rate": float(false_alarm_rate)
        }

    @staticmethod
    def calculate_regression(y_true, y_pred):
        """
        Calculates MAE and RMSE for continuous values (e.g. Risk Scores).
        """
        if not len(y_true):
            return {"n_samples": 0, "mae": None, "rmse": None}
            
        mae = mean_absolute_error(y_true, y_pred)
        rmse = np.sqrt(mean_squared_error(y_true, y_pred))
        
        return {
            "n_samples": len(y_true),
            "mae": float(mae),
            "rmse": float(rmse)
        }
        
    @staticmethod
    def calculate_delivery_metrics(timestamps_trigger, timestamps_delivered):
        """
        Calculates Delivery Success % and Latency Stats.
        """
        n_attempted = len(timestamps_trigger)
        delays = []
        for t_trig, t_del in zip(timestamps_trigger, timestamps_delivered):
            if t_del is not None:
                delay = (t_del - t_trig).total_seconds()
                if delay >= 0:
                    delays.append(delay)
                    
        n_delivered = len(delays)
        success_pct = (n_delivered / n_attempted * 100) if n_attempted > 0 else 0.0
        
        return {
            "attempted": n_attempted,
            "delivered": n_delivered,
            "success_pct": float(success_pct),
            "median_delay_sec": float(np.median(delays)) if delays else None,
            "p95_delay_sec": float(np.percentile(delays, 95)) if delays else None,
            "p99_delay_sec": float(np.percentile(delays, 99)) if delays else None,
        }
