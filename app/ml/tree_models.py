"""
Implementação em Python Puro de Árvores de Decisão e Random Forest (Regressor e Classifier).
Totalmente autocontida, sem dependência de DLLs compiladas de terceiros.
"""

import math
import random
import statistics
from typing import List, Optional, Tuple, Dict, Any, Union


class TreeNode:
    def __init__(
        self,
        feature_idx: Optional[int] = None,
        threshold: Optional[float] = None,
        left: Optional["TreeNode"] = None,
        right: Optional["TreeNode"] = None,
        value: Optional[Union[float, str]] = None,
        probabilities: Optional[Dict[str, float]] = None
    ):
        self.feature_idx = feature_idx
        self.threshold = threshold
        self.left = left
        self.right = right
        self.value = value
        self.probabilities = probabilities or {}

    @property
    def is_leaf(self) -> bool:
        return self.value is not None


def _variance(values: List[float]) -> float:
    n = len(values)
    if n <= 1:
        return 0.0
    mean_val = sum(values) / n
    return sum((x - mean_val) ** 2 for x in values) / n


def _gini(labels: List[str]) -> float:
    n = len(labels)
    if n == 0:
        return 0.0
    counts: Dict[str, int] = {}
    for l in labels:
        counts[l] = counts.get(l, 0) + 1
    return 1.0 - sum((cnt / n) ** 2 for cnt in counts.values())


class DecisionTreeRegressor:
    def __init__(self, max_depth: int = 5, min_samples_split: int = 4, max_features: Optional[Union[int, str]] = None):
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.max_features = max_features
        self.root: Optional[TreeNode] = None

    def fit(self, X: List[List[float]], y: List[float]) -> "DecisionTreeRegressor":
        self.root = self._build_tree(X, y, depth=0)
        return self

    def _build_tree(self, X: List[List[float]], y: List[float], depth: int) -> TreeNode:
        n_samples = len(X)
        if n_samples == 0:
            return TreeNode(value=0.0)
        n_features = len(X[0])

        current_var = _variance(y)
        mean_y = sum(y) / n_samples

        if depth >= self.max_depth or n_samples < self.min_samples_split or current_var < 1e-6:
            return TreeNode(value=mean_y)

        feat_subset_size = n_features
        if self.max_features == "sqrt":
            feat_subset_size = max(1, int(math.sqrt(n_features)))
        elif isinstance(self.max_features, int):
            feat_subset_size = min(self.max_features, n_features)

        candidate_features = random.sample(range(n_features), feat_subset_size)

        best_feat = None
        best_thresh = None
        best_score = -1.0
        total_var = current_var * n_samples

        for f_idx in candidate_features:
            values = sorted(set(row[f_idx] for row in X))
            if len(values) <= 1:
                continue

            step = max(1, len(values) // 12)
            thresholds = [values[i] for i in range(0, len(values), step)]

            for t in thresholds:
                left_y, right_y = [], []
                for row, target in zip(X, y):
                    if row[f_idx] <= t:
                        left_y.append(target)
                    else:
                        right_y.append(target)

                if not left_y or not right_y:
                    continue

                var_reduction = total_var - (_variance(left_y) * len(left_y) + _variance(right_y) * len(right_y))
                if var_reduction > best_score:
                    best_score = var_reduction
                    best_feat = f_idx
                    best_thresh = t

        if best_feat is None or best_score <= 0:
            return TreeNode(value=mean_y)

        left_X, left_y, right_X, right_y = [], [], [], []
        for row, target in zip(X, y):
            if row[best_feat] <= best_thresh:
                left_X.append(row)
                left_y.append(target)
            else:
                right_X.append(row)
                right_y.append(target)

        left_node = self._build_tree(left_X, left_y, depth + 1)
        right_node = self._build_tree(right_X, right_y, depth + 1)

        return TreeNode(feature_idx=best_feat, threshold=best_thresh, left=left_node, right=right_node)

    def predict_one(self, x: List[float]) -> float:
        node = self.root
        while node and not node.is_leaf:
            if x[node.feature_idx] <= node.threshold:
                node = node.left
            else:
                node = node.right
        return float(node.value if node else 0.0)

    def predict(self, X: List[List[float]]) -> List[float]:
        return [self.predict_one(x) for x in X]


class RandomForestRegressor:
    def __init__(self, n_estimators: int = 15, max_depth: int = 5, min_samples_split: int = 4, max_features: str = "sqrt", seed: int = 42):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.max_features = max_features
        self.seed = seed
        self.trees: List[DecisionTreeRegressor] = []

    def fit(self, X: List[List[float]], y: List[float]) -> "RandomForestRegressor":
        random.seed(self.seed)
        n_samples = len(X)
        self.trees = []

        for _ in range(self.n_estimators):
            indices = [random.randint(0, n_samples - 1) for _ in range(n_samples)]
            X_boot = [X[i] for i in indices]
            y_boot = [y[i] for i in indices]

            tree = DecisionTreeRegressor(
                max_depth=self.max_depth,
                min_samples_split=self.min_samples_split,
                max_features=self.max_features
            )
            tree.fit(X_boot, y_boot)
            self.trees.append(tree)
        return self

    def predict_one(self, x: List[float]) -> float:
        preds = [tree.predict_one(x) for tree in self.trees]
        return sum(preds) / len(preds) if preds else 0.0

    def predict(self, X: List[List[float]]) -> List[float]:
        return [self.predict_one(x) for x in X]


class DecisionTreeClassifier:
    def __init__(self, max_depth: int = 5, min_samples_split: int = 4, max_features: Optional[Union[int, str]] = None):
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.max_features = max_features
        self.root: Optional[TreeNode] = None
        self.classes_: List[str] = []

    def fit(self, X: List[List[float]], y: List[str]) -> "DecisionTreeClassifier":
        self.classes_ = sorted(list(set(y)))
        self.root = self._build_tree(X, y, depth=0)
        return self

    def _leaf_values(self, y: List[str]) -> Tuple[str, Dict[str, float]]:
        counts: Dict[str, int] = {}
        for item in y:
            counts[item] = counts.get(item, 0) + 1
        majority = max(counts.items(), key=lambda pair: pair[1])[0]
        total = len(y)
        probs = {c: counts.get(c, 0) / total for c in self.classes_}
        return majority, probs

    def _build_tree(self, X: List[List[float]], y: List[str], depth: int) -> TreeNode:
        n_samples = len(X)
        if n_samples == 0:
            return TreeNode(value="")
        n_features = len(X[0])

        current_gini = _gini(y)
        if depth >= self.max_depth or n_samples < self.min_samples_split or len(set(y)) == 1:
            maj, probs = self._leaf_values(y)
            return TreeNode(value=maj, probabilities=probs)

        feat_subset_size = n_features
        if self.max_features == "sqrt":
            feat_subset_size = max(1, int(math.sqrt(n_features)))
        elif isinstance(self.max_features, int):
            feat_subset_size = min(self.max_features, n_features)

        candidate_features = random.sample(range(n_features), feat_subset_size)

        best_feat = None
        best_thresh = None
        best_gain = -1.0

        for f_idx in candidate_features:
            values = sorted(set(row[f_idx] for row in X))
            if len(values) <= 1:
                continue

            step = max(1, len(values) // 10)
            thresholds = [values[i] for i in range(0, len(values), step)]

            for t in thresholds:
                left_y, right_y = [], []
                for row, label in zip(X, y):
                    if row[f_idx] <= t:
                        left_y.append(label)
                    else:
                        right_y.append(label)

                if not left_y or not right_y:
                    continue

                w_left = len(left_y) / n_samples
                w_right = len(right_y) / n_samples
                gain = current_gini - (w_left * _gini(left_y) + w_right * _gini(right_y))

                if gain > best_gain:
                    best_gain = gain
                    best_feat = f_idx
                    best_thresh = t

        if best_feat is None or best_gain <= 0:
            maj, probs = self._leaf_values(y)
            return TreeNode(value=maj, probabilities=probs)

        left_X, left_y, right_X, right_y = [], [], [], []
        for row, label in zip(X, y):
            if row[best_feat] <= best_thresh:
                left_X.append(row)
                left_y.append(label)
            else:
                right_X.append(row)
                right_y.append(label)

        left_node = self._build_tree(left_X, left_y, depth + 1)
        right_node = self._build_tree(right_X, right_y, depth + 1)

        return TreeNode(feature_idx=best_feat, threshold=best_thresh, left=left_node, right=right_node)

    def predict_one(self, x: List[float]) -> Tuple[str, Dict[str, float]]:
        node = self.root
        while node and not node.is_leaf:
            if x[node.feature_idx] <= node.threshold:
                node = node.left
            else:
                node = node.right
        return (str(node.value), node.probabilities) if node else ("", {})

    def predict(self, X: List[List[float]]) -> List[str]:
        return [self.predict_one(x)[0] for x in X]


class RandomForestClassifier:
    def __init__(self, n_estimators: int = 15, max_depth: int = 5, min_samples_split: int = 4, max_features: str = "sqrt", seed: int = 42):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.max_features = max_features
        self.seed = seed
        self.trees: List[DecisionTreeClassifier] = []
        self.classes_: List[str] = []

    def fit(self, X: List[List[float]], y: List[str]) -> "RandomForestClassifier":
        random.seed(self.seed)
        self.classes_ = sorted(list(set(y)))
        n_samples = len(X)
        self.trees = []

        for _ in range(self.n_estimators):
            indices = [random.randint(0, n_samples - 1) for _ in range(n_samples)]
            X_boot = [X[i] for i in indices]
            y_boot = [y[i] for i in indices]

            tree = DecisionTreeClassifier(
                max_depth=self.max_depth,
                min_samples_split=self.min_samples_split,
                max_features=self.max_features
            )
            tree.fit(X_boot, y_boot)
            self.trees.append(tree)
        return self

    def predict_one(self, x: List[float]) -> Tuple[str, Dict[str, float]]:
        cum_probs: Dict[str, float] = {c: 0.0 for c in self.classes_}
        votes: Dict[str, int] = {}

        for tree in self.trees:
            cls_name, prob_dict = tree.predict_one(x)
            votes[cls_name] = votes.get(cls_name, 0) + 1
            for c, p in prob_dict.items():
                cum_probs[c] = cum_probs.get(c, 0.0) + (p / self.n_estimators)

        majority = max(votes.items(), key=lambda pair: pair[1])[0] if votes else (self.classes_[0] if self.classes_ else "")
        return majority, cum_probs

    def predict(self, X: List[List[float]]) -> List[str]:
        return [self.predict_one(x)[0] for x in X]
