# ==========================================
# CELL 54 — SAINT ARCHITECTURE
# ==========================================

import torch
import torch.nn as nn


class SAINT(nn.Module):

    def __init__(
        self,
        cat_cardinalities,
        num_numeric_features,
        embedding_dim=32,
        num_heads=4,
        num_layers=3,
        dropout=0.2,
        num_classes=3
    ):
        super().__init__()

        self.num_categorical_features = len(cat_cardinalities)
        self.num_numeric_features = num_numeric_features

        # ------------------------------------------
        # Categorical feature embeddings
        # ------------------------------------------

        self.cat_embeddings = nn.ModuleList([
            nn.Embedding(cardinality, embedding_dim)
            for cardinality in cat_cardinalities
        ])

        # ------------------------------------------
        # Numerical feature embeddings
        # Each numerical feature is projected into
        # the same embedding space.
        # ------------------------------------------

        self.num_embeddings = nn.ModuleList([
            nn.Linear(1, embedding_dim)
            for _ in range(num_numeric_features)
        ])

        # ------------------------------------------
        # Feature type embeddings
        # Helps distinguish categorical and numerical
        # feature tokens.
        # ------------------------------------------

        self.cat_type_embedding = nn.Parameter(
            torch.randn(1, 1, embedding_dim)
        )

        self.num_type_embedding = nn.Parameter(
            torch.randn(1, 1, embedding_dim)
        )

        # ------------------------------------------
        # Transformer encoder
        # ------------------------------------------

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=embedding_dim,
            nhead=num_heads,
            dim_feedforward=128,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True
        )

        self.transformer = nn.TransformerEncoder(
            encoder_layer,
            num_layers=num_layers
        )

        self.norm = nn.LayerNorm(embedding_dim)

        # ------------------------------------------
        # Classification head
        # ------------------------------------------

        total_features = (
            self.num_categorical_features
            + self.num_numeric_features
        )

        self.classifier = nn.Sequential(
            nn.Linear(
                total_features * embedding_dim,
                128
            ),
            nn.GELU(),
            nn.Dropout(dropout),

            nn.Linear(128, 64),
            nn.GELU(),
            nn.Dropout(dropout),

            nn.Linear(64, num_classes)
        )

    def forward(self, x_cat, x_num):

        # ------------------------------------------
        # Categorical tokens
        # ------------------------------------------

        cat_tokens = []

        for i, embedding_layer in enumerate(
            self.cat_embeddings
        ):

            token = embedding_layer(
                x_cat[:, i]
            )

            token = token + self.cat_type_embedding.squeeze(1)

            cat_tokens.append(token)

        cat_tokens = torch.stack(
            cat_tokens,
            dim=1
        )

        # ------------------------------------------
        # Numerical tokens
        # ------------------------------------------

        num_tokens = []

        for i, embedding_layer in enumerate(
            self.num_embeddings
        ):

            value = x_num[:, i].unsqueeze(1)

            token = embedding_layer(value)

            token = token + self.num_type_embedding.squeeze(1)

            num_tokens.append(token)

        num_tokens = torch.stack(
            num_tokens,
            dim=1
        )

        # ------------------------------------------
        # Combine all feature tokens
        # ------------------------------------------

        x = torch.cat(
            [cat_tokens, num_tokens],
            dim=1
        )

        # ------------------------------------------
        # Self-attention across all features
        # ------------------------------------------

        x = self.transformer(x)

        x = self.norm(x)

        # ------------------------------------------
        # Flatten feature representations
        # ------------------------------------------

        x = x.flatten(
            start_dim=1
        )

        # ------------------------------------------
        # Classification
        # ------------------------------------------

        output = self.classifier(x)

        return output


# ==========================================
# SAINT configuration
# ==========================================

saint_cat_cardinalities = [
    17,  # Course
    17,  # Previous qualification
    2,   # Displaced
    2,   # Debtor
    2,   # Tuition fees up to date
    2,   # Scholarship holder
    2    # International
]

saint_model = SAINT(
    cat_cardinalities=saint_cat_cardinalities,
    num_numeric_features=8,
    embedding_dim=32,
    num_heads=4,
    num_layers=3,
    dropout=0.2,
    num_classes=3
)

print(saint_model)

# Count trainable parameters
saint_total_params = sum(
    p.numel()
    for p in saint_model.parameters()
    if p.requires_grad
)

print("\nTotal trainable parameters:", saint_total_params)

# ==========================================
# LOAD TRAINED SAINT MODEL
# ==========================================

import os
import torch

MODEL_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "models",
    "saint_dropout_prediction_model.pth"
)

MODEL_PATH = os.path.abspath(MODEL_PATH)

checkpoint = torch.load(
    MODEL_PATH,
    map_location="cpu"
)

model = SAINT(
    cat_cardinalities=checkpoint["categorical_cardinalities"],
    num_numeric_features=checkpoint["num_numeric_features"],
    embedding_dim=checkpoint["embedding_dim"],
    num_heads=checkpoint["num_heads"],
    num_layers=checkpoint["num_transformer_layers"],
    dropout=0.2,
    num_classes=checkpoint["num_classes"]
)

model.load_state_dict(checkpoint["model_state_dict"])

model.eval()

print("SAINT model loaded successfully!")
print("Model path:", MODEL_PATH)

# ==========================================
# PREDICTION FUNCTION
# ==========================================

# ==========================================
# PREDICTION FUNCTION
# ==========================================

def predict_student(input_data):
    """
    Predict student outcome using the trained SAINT model.
    """

    import pickle
    import pandas as pd
    import math

    # Load preprocessing configuration
    preprocessing_path = os.path.join(
        os.path.dirname(__file__),
        "..",
        "models",
        "saint_preprocessing.pkl"
    )

    preprocessing_path = os.path.abspath(preprocessing_path)

    with open(preprocessing_path, "rb") as f:
        preprocessing_config = pickle.load(f)

    # Convert input dictionary to DataFrame
    input_df = pd.DataFrame(
        [input_data],
        columns=preprocessing_config["selected_features"]
    )

    categorical_features = preprocessing_config["categorical_features"]
    numerical_features = preprocessing_config["numerical_features"]

    # Validate numerical input values
    for feature in numerical_features:
        value = input_df[feature].iloc[0]

        if pd.isna(value):
            raise ValueError(
                f"Missing or invalid numerical value for feature: {feature}"
            )

    # Scale numerical features
    scaler = preprocessing_config["scaler"]

    numerical_data = scaler.transform(
        input_df[numerical_features]
    )

    # Validate scaled values
    if not all(math.isfinite(float(value)) for value in numerical_data.flatten()):
        raise ValueError(
            "Numerical preprocessing generated an invalid value. "
            "Please check the input values."
        )

    # Encode categorical features
    category_mappings = preprocessing_config["category_mappings"]

    categorical_data = []

    for feature in categorical_features:
        mapping = category_mappings[feature]
        value = input_df[feature].iloc[0]

        encoded_value = mapping.get(value, 0)
        categorical_data.append(int(encoded_value))

    # Convert to tensors
    x_cat = torch.tensor(
        [categorical_data],
        dtype=torch.long
    )

    x_num = torch.tensor(
        numerical_data,
        dtype=torch.float32
    )

    # Model prediction
    with torch.no_grad():
        output = model(x_cat, x_num)

        probabilities = torch.softmax(output, dim=1)[0]

        # Check model output
        if not torch.isfinite(probabilities).all():
            raise ValueError(
                "The model generated invalid probability values. "
                "Please check the input data and preprocessing configuration."
            )

        predicted_class = torch.argmax(probabilities).item()

    class_names = [
        "Dropout",
        "Enrolled",
        "Graduate"
    ]

    prediction = class_names[predicted_class]

    # Convert values to safe Python floats
    dropout_probability = float(probabilities[0].item())
    enrolled_probability = float(probabilities[1].item())
    graduate_probability = float(probabilities[2].item())

    return {
        "prediction": prediction,
        "dropout_probability": dropout_probability,
        "enrolled_probability": enrolled_probability,
        "graduate_probability": graduate_probability
    }