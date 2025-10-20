"""
Synonym mappings for ML/AI technical terms to improve keyword matching.
"""

# ML/AI term synonyms - maps terms to their common variations
ML_SYNONYMS = {
    # Neural Networks
    "neural": ["neural", "ann", "network"],
    "network": ["network", "net", "networks"],
    "neuron": ["neuron", "neurons", "node", "nodes", "unit", "units"],
    "layer": ["layer", "layers"],
    "activation": ["activation", "activations"],

    # Deep Learning
    "deep": ["deep", "hierarchical"],
    "learning": ["learning", "learn", "learned", "learns"],
    "training": ["training", "train", "trained", "trains"],
    "optimization": ["optimization", "optimize", "optimizing", "optimized", "optimizer"],

    # Architectures
    "convolutional": ["convolutional", "convolution", "conv", "cnn"],
    "recurrent": ["recurrent", "rnn", "recursive"],
    "transformer": ["transformer", "transformers", "attention"],
    "attention": ["attention", "self-attention", "multihead"],

    # Techniques
    "backpropagation": ["backpropagation", "backprop", "gradient"],
    "gradient": ["gradient", "gradients", "grad"],
    "regularization": ["regularization", "regularize", "regularized"],
    "normalization": ["normalization", "normalize", "normalized", "norm"],
    "dropout": ["dropout", "drop"],

    # Architectures (specific)
    "resnet": ["resnet", "residual"],
    "densenet": ["densenet", "dense"],
    "vgg": ["vgg"],
    "unet": ["unet", "u-net"],
    "gan": ["gan", "generative", "adversarial"],
    "vae": ["vae", "variational", "autoencoder"],

    # ML Types
    "supervised": ["supervised", "classification", "regression"],
    "unsupervised": ["unsupervised", "clustering"],
    "reinforcement": ["reinforcement", "rl", "agent"],

    # NLP
    "language": ["language", "nlp", "text", "linguistic"],
    "embedding": ["embedding", "embeddings", "vector", "representation"],
    "tokenization": ["tokenization", "tokenize", "token", "tokens"],
    "bert": ["bert", "transformer"],
    "gpt": ["gpt", "generative"],

    # Computer Vision
    "vision": ["vision", "visual", "image", "images"],
    "detection": ["detection", "detect", "detector"],
    "segmentation": ["segmentation", "segment", "mask", "masking"],
    "classification": ["classification", "classify", "classifier"],

    # Data
    "data": ["data", "dataset", "datasets"],
    "preprocessing": ["preprocessing", "preprocess", "preparation"],
    "augmentation": ["augmentation", "augment", "augmented"],
    "feature": ["feature", "features"],

    # Model Components
    "encoder": ["encoder", "encode", "encoding"],
    "decoder": ["decoder", "decode", "decoding"],
    "pooling": ["pooling", "pool", "pooled"],
    "fully-connected": ["fully-connected", "dense", "fc", "linear"],

    # Metrics
    "accuracy": ["accuracy", "acc", "accurate"],
    "precision": ["precision", "precise"],
    "recall": ["recall", "sensitivity"],
    "loss": ["loss", "losses", "error", "errors"],

    # Infrastructure
    "deployment": ["deployment", "deploy", "deployed", "serving"],
    "inference": ["inference", "predict", "prediction", "predictions"],
    "mlops": ["mlops", "ml-ops", "operations"],

    # Ethics & Fairness
    "fairness": ["fairness", "fair", "bias", "unbiased"],
    "interpretability": ["interpretability", "interpretable", "explainable", "explainability"],
    "privacy": ["privacy", "private", "differential"],
}


def expand_keywords_with_synonyms(keywords: list) -> list:
    """
    Expand keywords with their synonyms to improve matching.

    Args:
        keywords: List of keywords

    Returns:
        Expanded list including original keywords and synonyms
    """
    expanded = set(keywords)  # Start with original keywords

    for keyword in keywords:
        keyword_lower = keyword.lower()

        # Check if this keyword has synonyms
        for term, synonyms in ML_SYNONYMS.items():
            if keyword_lower == term or keyword_lower in synonyms:
                # Add all synonyms
                expanded.update(synonyms)
                break

    return list(expanded)


def normalize_keyword(keyword: str) -> str:
    """
    Normalize a keyword (simple lemmatization).

    Args:
        keyword: Single keyword

    Returns:
        Normalized form
    """
    keyword = keyword.lower().strip()

    # Simple plural handling
    if keyword.endswith('ies'):
        return keyword[:-3] + 'y'
    elif keyword.endswith('es'):
        return keyword[:-2]
    elif keyword.endswith('s') and len(keyword) > 3:
        # Be careful not to remove 's' from words like "class", "loss"
        if not keyword.endswith(('ss', 'us')):
            return keyword[:-1]

    # Handle common ML term variations
    replacements = {
        'optimisation': 'optimization',
        'normalisation': 'normalization',
        'regularisation': 'regularization',
        'generalisation': 'generalization',
        'learnt': 'learned',
    }

    return replacements.get(keyword, keyword)


def process_keywords_with_synonyms(keywords: list, max_keywords: int = 30) -> list:
    """
    Process keywords: normalize, expand with synonyms, and deduplicate.

    Args:
        keywords: Original keywords list
        max_keywords: Maximum number of keywords to return

    Returns:
        Processed keywords list
    """
    # First normalize
    normalized = [normalize_keyword(kw) for kw in keywords]

    # Then expand with synonyms
    expanded = expand_keywords_with_synonyms(normalized)

    # Deduplicate and limit
    unique_keywords = list(set(expanded))

    # Prioritize: original keywords first, then synonyms
    prioritized = []
    original_set = set(normalized)

    # Add original keywords first
    for kw in unique_keywords:
        if kw in original_set:
            prioritized.append(kw)

    # Then add synonyms
    for kw in unique_keywords:
        if kw not in original_set and len(prioritized) < max_keywords:
            prioritized.append(kw)

    return prioritized[:max_keywords]
