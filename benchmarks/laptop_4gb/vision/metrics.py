"""Metrics shared by vision/ and classification/.

Label 0 = correct/complete (the only state BASIR may accept). Any other label means
the attempt must stay open, so predicting 0 for it is a FALSE COMPLETION.
"""
import numpy as np
from sklearn.metrics import accuracy_score, f1_score


def frame_metrics(y, pred):
    y, pred = np.asarray(y), np.asarray(pred)
    open_ = y != 0
    return dict(accuracy=float(accuracy_score(y, pred)),
                macro_f1=float(f1_score(y, pred, average='macro', labels=[0, 1, 2, 3], zero_division=0)),
                incorrect_recall=float((pred[y == 1] == 1).mean()) if (y == 1).any() else None,
                missing_recall=float((pred[y == 2] == 2).mean()) if (y == 2).any() else None,
                obscured_recall=float((pred[y == 3] == 3).mean()) if (y == 3).any() else None,
                open_frames=int(open_.sum()), false_completion_frames=int((pred[open_] == 0).sum()),
                false_completion_rate=float((pred[open_] == 0).mean()))
