"""
EduTrackAI - SAINT (Self-Attention and Intersample Attention Transformer) Training Pipeline
Reproducibility script for Student Dropout Prediction.

Dataset: Higher Education Students Dropout and Academic Success (4,424 instances)
Classes: 0: Dropout, 1: Enrolled, 2: Graduate
"""

import os
import math
import pickle
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, classification_report, f1_score, roc_auc_score

# ==============================================================================
# 1. MODEL ARCHITECTURE
# ==============================================================================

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

        # Categorical feature embeddings
        self.cat_embeddings = nn.ModuleList([
            nn.Embedding(cardinality, embedding_dim)
            for cardinality in cat_cardinalities
        ])

        # Numerical feature projection
        self.num_embeddings = nn.ModuleList([
            nn.Linear(1, embedding_dim)
            for _ in range(num_numeric_features)
        ])

        # Feature type embeddings (distinguish categorical vs numerical tokens)
        self.cat_type_embedding = nn.Parameter(torch.randn(1, 1, embedding_dim))
        self.num_type_embedding = nn.Parameter(torch.randn(1, 1, embedding_dim))

        # Transformer encoder
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=embedding_dim,
            nhead=num_heads,
            dim_feedforward=128,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True
        )
        self.transformer = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        self.norm = nn.LayerNorm(embedding_dim)

        # Classification MLP head
        total_features = self.num_categorical_features + self.num_numeric_features
        self.classifier = nn.Sequential(
            nn.Linear(total_features * embedding_dim, 128),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(128, 64),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(64, num_classes)
        )

    def forward(self, x_cat, x_num):
        # Categorical tokens
        cat_tokens = []
        for i, embedding_layer in enumerate(self.cat_embeddings):
            token = embedding_layer(x_cat[:, i])
            token = token + self.cat_type_embedding.squeeze(1)
            cat_tokens.append(token)
        cat_tokens = torch.stack(cat_tokens, dim=1)

        # Numerical tokens
        num_tokens = []
        for i, embedding_layer in enumerate(self.num_embeddings):
            value = x_num[:, i].unsqueeze(1)
            token = embedding_layer(value)
            token = token + self.num_type_embedding.squeeze(1)
            num_tokens.append(token)
        num_tokens = torch.stack(num_tokens, dim=1)

        # Self-attention over combined feature tokens
        x = torch.cat([cat_tokens, num_tokens], dim=1)
        x = self.transformer(x)
        x = self.norm(x)
        x = x.flatten(start_dim=1)
        return self.classifier(x)

# ==============================================================================
# 2. DATASET DEFINITION & REPRODUCIBLE PREPROCESSING
# ==============================================================================

CATEGORICAL_FEATURES = [
    'Course', 'Previous qualification', 'Displaced', 'Debtor',
    'Tuition fees up to date', 'Scholarship holder', 'International'
]

NUMERICAL_FEATURES = [
    'Previous qualification (grade)', 'Admission grade', 'Age at enrollment',
    'Curricular units 1st sem (enrolled)', 'Curricular units 1st sem (evaluations)',
    'Curricular units 1st sem (approved)', 'Curricular units 1st sem (grade)',
    'Curricular units 1st sem (without evaluations)'
]

TARGET_MAPPING = {'Dropout': 0, 'Enrolled': 1, 'Graduate': 2}
CLASS_NAMES = ['Dropout', 'Enrolled', 'Graduate']

class StudentDataset(Dataset):
    def __init__(self, x_cat, x_num, y):
        self.x_cat = torch.tensor(x_cat, dtype=torch.long)
        self.x_num = torch.tensor(x_num, dtype=torch.float32)
        self.y = torch.tensor(y, dtype=torch.long)

    def __len__(self):
        return len(self.y)

    def __getitem__(self, idx):
        return self.x_cat[idx], self.x_num[idx], self.y[idx]

def prepare_data(data_path, random_state=42):
    df = pd.read_csv(data_path)
    
    # Feature mappings
    category_mappings = {}
    cat_data = []
    cat_cardinalities = []

    for col in CATEGORICAL_FEATURES:
        unique_vals = sorted(df[col].unique())
        mapping = {val: idx for idx, val in enumerate(unique_vals)}
        category_mappings[col] = mapping
        cat_cardinalities.append(len(unique_vals))
        cat_data.append(df[col].map(mapping).values)

    X_cat = np.column_stack(cat_data)
    
    # Standardize numerical features
    scaler = StandardScaler()
    X_num = scaler.fit_transform(df[NUMERICAL_FEATURES])
    
    # Target encoding
    y = df['Target'].map(TARGET_MAPPING).values

    # Train / Test split (80/20 stratified)
    indices = np.arange(len(df))
    train_idx, test_idx = train_test_split(indices, test_size=0.2, random_state=random_state, stratify=y)

    train_dataset = StudentDataset(X_cat[train_idx], X_num[train_idx], y[train_idx])
    test_dataset = StudentDataset(X_cat[test_idx], X_num[test_idx], y[test_idx])

    prep_config = {
        'selected_features': CATEGORICAL_FEATURES + NUMERICAL_FEATURES,
        'categorical_features': CATEGORICAL_FEATURES,
        'numerical_features': NUMERICAL_FEATURES,
        'scaler': scaler,
        'categorical_cardinalities': cat_cardinalities,
        'target_mapping': TARGET_MAPPING,
        'category_mappings': category_mappings
    }

    return train_dataset, test_dataset, prep_config, cat_cardinalities

# ==============================================================================
# 3. TRAINING ROUTINE
# ==============================================================================

def train_model(data_path, output_dir="./models", epochs=50, batch_size=64, lr=1e-3, weight_decay=1e-4):
    os.makedirs(output_dir, exist_ok=True)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    train_set, test_set, prep_config, cat_cardinalities = prepare_data(data_path)
    train_loader = DataLoader(train_set, batch_size=batch_size, shuffle=True)
    test_loader = DataLoader(test_set, batch_size=batch_size, shuffle=False)

    model = SAINT(
        cat_cardinalities=cat_cardinalities,
        num_numeric_features=len(NUMERICAL_FEATURES),
        embedding_dim=32,
        num_heads=4,
        num_layers=3,
        dropout=0.2,
        num_classes=3
    ).to(device)

    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='max', factor=0.5, patience=5)

    best_val_f1 = 0.0
    best_state = None

    print(f"[*] Training SAINT Model on {device.type.upper()} ({sum(p.numel() for p in model.parameters() if p.requires_grad):,} params)...")

    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        for x_cat, x_num, y in train_loader:
            x_cat, x_num, y = x_cat.to(device), x_num.to(device), y.to(device)
            optimizer.zero_grad()
            out = model(x_cat, x_num)
            loss = criterion(out, y)
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(y)

        train_loss = total_loss / len(train_set)

        # Validation
        model.eval()
        all_preds = []
        all_targets = []
        with torch.no_grad():
            for x_cat, x_num, y in test_loader:
                x_cat, x_num = x_cat.to(device), x_num.to(device)
                out = model(x_cat, x_num)
                preds = torch.argmax(out, dim=1).cpu().numpy()
                all_preds.extend(preds)
                all_targets.extend(y.numpy())

        val_acc = accuracy_score(all_targets, all_preds)
        val_f1 = f1_score(all_targets, all_preds, average='macro')
        scheduler.step(val_f1)

        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            best_state = model.state_dict().copy()

        if epoch % 10 == 0 or epoch == epochs:
            print(f"Epoch [{epoch:02d}/{epochs:02d}] - Loss: {train_loss:.4f} | Val Acc: {val_acc*100:.2f}% | Macro-F1: {val_f1:.4f}")

    # Save Checkpoint
    checkpoint = {
        'model_state_dict': best_state,
        'num_numeric_features': len(NUMERICAL_FEATURES),
        'num_categorical_features': len(CATEGORICAL_FEATURES),
        'categorical_cardinalities': cat_cardinalities,
        'embedding_dim': 32,
        'num_heads': 4,
        'num_transformer_layers': 3,
        'feedforward_dim': 128,
        'num_classes': 3,
        'class_names': CLASS_NAMES
    }

    model_save_path = os.path.join(output_dir, "saint_dropout_prediction_model.pth")
    torch.save(checkpoint, model_save_path)

    prep_save_path = os.path.join(output_dir, "saint_preprocessing.pkl")
    with open(prep_save_path, "wb") as f:
        pickle.dump(prep_config, f)

    print(f"[+] Successfully saved SAINT checkpoint to: {model_save_path}")
    print(f"[+] Successfully saved preprocessing config to: {prep_save_path}")

if __name__ == "__main__":
    DATA_PATH = os.path.join(os.path.dirname(__file__), "Backend", "database", "student_model_data.csv")
    if os.path.exists(DATA_PATH):
        train_model(DATA_PATH)
    else:
        print(f"[!] Dataset not found at {DATA_PATH}")
