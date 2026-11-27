"""离线 Embedding — TF-IDF + SVD（从 trea 继承的预训练模型）

纯离线运行，无需 API 调用。学习路径用 TF-IDF+SVD+L2 归一化 (256维)，
习题和查询共用同一个模型。
"""

import os
import pickle
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from config.settings import PATH_MODEL_DIR


class OfflineEmbedder:
    """TF-IDF + SVD + L2 归一化 Embedding（学习路径模型，256维）"""

    def __init__(self):
        self.dim: int = 256
        self.vectorizer: TfidfVectorizer = None
        self.svd: TruncatedSVD = None
        self._loaded = False

    # ================================================================
    # 加载
    # ================================================================

    def load(self, model_dir: str = PATH_MODEL_DIR):
        """从磁盘加载预训练模型"""
        if not os.path.exists(model_dir):
            print(f"[OfflineEmbedder] 模型目录不存在: {model_dir}")
            return False

        try:
            dim_path = os.path.join(model_dir, "dim.txt")
            with open(dim_path, "r") as f:
                self.dim = int(f.read().strip())

            tfidf_path = os.path.join(model_dir, "tfidf.pkl")
            with open(tfidf_path, "rb") as f:
                self.vectorizer = pickle.load(f)

            svd_path = os.path.join(model_dir, "svd.pkl")
            with open(svd_path, "rb") as f:
                self.svd = pickle.load(f)

            self._loaded = True
            print(f"[OfflineEmbedder] 模型加载完成: {self.actual_dim}维 TF-IDF+SVD（配置写的是 {self.dim}）")
            return True
        except Exception as e:
            print(f"[OfflineEmbedder] 模型加载失败: {e}")
            return False

    def is_ready(self) -> bool:
        return self._loaded

    @property
    def actual_dim(self) -> int:
        """返回 SVD 实际输出的向量维度

        n_components 是配置值（曾配成 256），但训练样本只有 51 个时，
        components_ 只有 51 行，transform 出来也只有 51 维——以它为准。
        """
        if self.svd is not None:
            comps = getattr(self.svd, "components_", None)
            if comps is not None:
                return comps.shape[0]
            return self.svd.n_components
        return self.dim

    # ================================================================
    # 嵌入
    # ================================================================

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """批量文档嵌入（索引时使用）"""
        if not self._loaded:
            return [[0.0] * self.actual_dim for _ in texts]

        tfidf = self.vectorizer.transform(texts)
        vecs = self.svd.transform(tfidf)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        normalized = (vecs / norms).astype(np.float32)
        return normalized.tolist()

    def embed_query(self, text: str) -> list[float]:
        """单条查询嵌入"""
        result = self.embed_documents([text])
        return result[0] if result else [0.0] * self.actual_dim


# 全局单例
offline_embedder = OfflineEmbedder()
