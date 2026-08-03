"""Load and run the material + height classifiers."""

import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image

DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'

_transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

_material_labels = {0: 'RC', 1: 'URM'}
_height_labels = {0: 'Low', 1: 'Mid', 2: 'High'}


def _build_resnet(num_classes):
    model = models.resnet50(weights=None)
    model.fc = nn.Linear(model.fc.in_features, num_classes)
    return model


def load_material_model(path='models/resnet50_v3.pth'):
    model = _build_resnet(2)
    model.load_state_dict(torch.load(path, map_location=DEVICE))
    model.to(DEVICE).eval()
    return model


def load_height_model(path='models/resnet50_height_v1.pth'):
    model = _build_resnet(3)
    model.load_state_dict(torch.load(path, map_location=DEVICE))
    model.to(DEVICE).eval()
    return model


def predict(model, pil_image, label_map):
    """Run one image through a model. Returns (predicted_label, confidence)."""
    x = _transform(pil_image.convert('RGB')).unsqueeze(0).to(DEVICE)
    with torch.no_grad():
        logits = model(x)
        probs = torch.softmax(logits, dim=1)[0].cpu().numpy()
    idx = int(probs.argmax())
    return label_map[idx], float(probs[idx]), {label_map[i]: float(probs[i]) for i in range(len(probs))}