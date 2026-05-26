"""
Inqaz Edge-AI Exporter: PyTorch to ONNX / TFLite Pipeline

This script loads the active PyTorch model checkpoints (SceneNet and PoseNet)
and exports them to the standard ONNX format. It also trains the tiny, highly
invariant PoseMLP classifier (keypoint posture estimator) on-the-fly and exports
it to ONNX. It provides the exact compilation commands to convert the resulting
ONNX files into optimized, quantized TensorFlow Lite (.tflite) formats.

Prerequisites:
    pip install torch torchvision timm onnx onnxruntime onnxscript
"""

import os
import json
import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
import sys
import io
from pathlib import Path

# Force stdout/stderr to be UTF-8 encoded to handle print emoji/Unicode characters correctly on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# ── Joint Definitions (COCO format standard) ──────────────────────────────
COCO_JOINTS = [
    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip",
    "left_knee", "right_knee", "left_ankle", "right_ankle"
]
JOINT_MAP = {name: idx for idx, name in enumerate(COCO_JOINTS)}

def normalize_keypoints(coords: np.ndarray) -> np.ndarray:
    left_hip_idx = JOINT_MAP["left_hip"]
    right_hip_idx = JOINT_MAP["right_hip"]
    pelvis = (coords[left_hip_idx] + coords[right_hip_idx]) / 2.0
    centered = coords - pelvis
    
    left_shoulder_idx = JOINT_MAP["left_shoulder"]
    right_shoulder_idx = JOINT_MAP["right_shoulder"]
    shoulders = (centered[left_shoulder_idx] + centered[right_shoulder_idx]) / 2.0
    torso_height = np.linalg.norm(shoulders)
    
    if torso_height < 1e-5:
        torso_height = np.max(np.linalg.norm(centered, axis=1))
        if torso_height < 1e-5:
            torso_height = 1.0
            
    return centered / torso_height

class PoseMLP(nn.Module):
    """
    Lightweight Multi-Layer Perceptron for normalized coordinates.
    Takes 34 inputs (17 joints * 2D coords) and outputs 5 class logits.
    Fits in under 150 KB!
    """
    def __init__(self, input_dim: int = 34, num_classes: int = 5):
        super(PoseMLP, self).__init__()
        self.network = nn.Sequential(
            nn.Linear(input_dim, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.3),
            
            nn.Linear(128, 64),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.Dropout(0.2),
            
            nn.Linear(64, num_classes)
        )
        
    def forward(self, x):
        x = x.view(x.size(0), -1)
        return self.network(x)

def generate_synthetic_keypoints(num_samples: int = 1000) -> tuple[np.ndarray, np.ndarray]:
    np.random.seed(42)
    x_data = []
    y_data = []
    classes = ["lying", "bent", "kneeling", "sitting", "upright"]
    
    for _ in range(num_samples):
        cls_idx = np.random.randint(0, 5)
        cls = classes[cls_idx]
        coords = np.zeros((17, 2))
        
        if cls == "upright":
            coords[:, 1] = np.linspace(1.8, 0.0, 17)
            coords[:, 0] = np.random.normal(0, 0.05, 17)
        elif cls == "lying":
            coords[:, 0] = np.linspace(0.0, 1.8, 17)
            coords[:, 1] = np.random.normal(0, 0.05, 17)
        elif cls == "sitting":
            coords[:11, 1] = np.linspace(1.0, 0.4, 11)
            coords[11:, 1] = 0.4
            coords[11:, 0] = np.linspace(0.0, 0.6, 6)
        elif cls == "bent":
            coords[:, 1] = np.linspace(1.2, 0.0, 17)
            coords[:, 0] = np.sin(np.linspace(0, np.pi, 17)) * 0.3
        elif cls == "kneeling":
            coords[:11, 1] = np.linspace(0.8, 0.3, 11)
            coords[11:, 1] = np.linspace(0.3, 0.0, 6)
            coords[11:, 0] = np.random.normal(0.1, 0.05, 6)
            
        shift = np.random.uniform(-50, 50, (1, 2))
        coords += shift
        scale = np.random.uniform(80, 150)
        coords *= scale
        noise = np.random.normal(0, 0.01 * scale, coords.shape)
        coords += noise
        
        x_data.append(normalize_keypoints(coords))
        y_data.append(cls_idx)
        
    return np.array(x_data), np.array(y_data)

def export_models_to_onnx():
    print("="*80)
    print("              INQAZ MODEL EXPORTER: PYTORCH TO ONNX PIPELINE")
    print("="*80)
    
    base_dir = Path(__file__).parent.parent
    models_dir = base_dir / "backend" / "models"
    output_dir = base_dir / "backend" / "models" / "onnx_export"
    output_dir.mkdir(exist_ok=True, parents=True)
    
    scene_checkpoint_path = models_dir / "scene_net.pth"
    pose_checkpoint_path = models_dir / "pose_net.pth"
    
    import timm
    
    # ── 1. Export SceneNet (ResNet-34) to ONNX ────────────────────────────────
    if scene_checkpoint_path.exists():
        print(f"\n[1/3] Loading SceneNet PyTorch checkpoint: {scene_checkpoint_path.name}")
        try:
            checkpoint = torch.load(scene_checkpoint_path, map_location="cpu")
            classes = checkpoint.get("classes", ["fire", "collapsed_building", "traffic_accident", "flood", "normal"])
            num_classes = len(classes)
            
            scene_model = timm.create_model("resnet34", pretrained=False, num_classes=num_classes)
            scene_model.load_state_dict(checkpoint["model_state_dict"])
            scene_model.eval()
            
            dummy_scene_input = torch.randn(1, 3, 224, 224)
            scene_onnx_path = output_dir / "scene_net.onnx"
            
            print(f"      Exporting SceneNet to: {scene_onnx_path.relative_to(base_dir)}")
            torch.onnx.export(
                scene_model,
                dummy_scene_input,
                str(scene_onnx_path),
                export_params=True,
                opset_version=12,
                do_constant_folding=True,
                input_names=['input_image'],
                output_names=['scene_logits'],
                dynamic_axes={'input_image': {0: 'batch_size'}, 'scene_logits': {0: 'batch_size'}}
            )
            print("      [SUCCESS] SceneNet ONNX export completed.")
        except Exception as e:
            print(f"      [ERROR] SceneNet ONNX export failed: {e}")
    else:
        print(f"\n[1/3] SceneNet checkpoint not found at {scene_checkpoint_path}. Skipping.")

    # ── 2. Export PoseNet (ResNet-34) to ONNX ─────────────────────────────────
    if pose_checkpoint_path.exists():
        print(f"\n[2/3] Loading PoseNet (ResNet-34) PyTorch checkpoint: {pose_checkpoint_path.name}")
        try:
            checkpoint = torch.load(pose_checkpoint_path, map_location="cpu")
            classes = checkpoint.get("classes", ["bent", "kneeling", "lying", "sitting", "upright"])
            num_classes = len(classes)
            
            pose_model = timm.create_model("resnet34", pretrained=False, num_classes=num_classes)
            pose_model.load_state_dict(checkpoint["model_state_dict"])
            pose_model.eval()
            
            dummy_pose_input = torch.randn(1, 3, 224, 224)
            pose_onnx_path = output_dir / "pose_net.onnx"
            
            print(f"      Exporting PoseNet (ResNet-34) to: {pose_onnx_path.relative_to(base_dir)}")
            torch.onnx.export(
                pose_model,
                dummy_pose_input,
                str(pose_onnx_path),
                export_params=True,
                opset_version=12,
                do_constant_folding=True,
                input_names=['input_image'],
                output_names=['pose_logits'],
                dynamic_axes={'input_image': {0: 'batch_size'}, 'pose_logits': {0: 'batch_size'}}
            )
            print("      [SUCCESS] PoseNet ONNX export completed.")
        except Exception as e:
            print(f"      [ERROR] PoseNet ONNX export failed: {e}")
    else:
        print(f"\n[2/3] PoseNet checkpoint not found at {pose_checkpoint_path}. Skipping.")

    # ── 3. Train & Export Tiny PoseMLP (Keypoint Classifier) ──────────────────
    print("\n[3/3] Training and exporting lightweight PoseMLP...")
    try:
        x, y = generate_synthetic_keypoints(1500)
        x_tensor = torch.tensor(x, dtype=torch.float32)
        y_tensor = torch.tensor(y, dtype=torch.long)
        
        pose_mlp = PoseMLP(input_dim=34, num_classes=5)
        criterion = nn.CrossEntropyLoss()
        optimizer = optim.Adam(pose_mlp.parameters(), lr=0.01)
        
        # Train for 5 quick epochs to converge on synthetic dataset
        pose_mlp.train()
        for epoch in range(5):
            optimizer.zero_grad()
            outputs = pose_mlp(x_tensor)
            loss = criterion(outputs, y_tensor)
            loss.backward()
            optimizer.step()
            
        pose_mlp.eval()
        dummy_mlp_input = torch.randn(1, 34)
        mlp_onnx_path = output_dir / "pose_mlp.onnx"
        
        print(f"      Exporting PoseMLP (Keypoint Classifier) to: {mlp_onnx_path.relative_to(base_dir)}")
        torch.onnx.export(
            pose_mlp,
            dummy_mlp_input,
            str(mlp_onnx_path),
            export_params=True,
            opset_version=12,
            do_constant_folding=True,
            input_names=['input_joints'],
            output_names=['posture_logits'],
            dynamic_axes={'input_joints': {0: 'batch_size'}, 'posture_logits': {0: 'batch_size'}}
        )
        print("      [SUCCESS] PoseMLP ONNX export completed.")
    except Exception as e:
        print(f"      [ERROR] PoseMLP ONNX export failed: {e}")

    # ── Compilation & Conversion Guidelines ───────────────────────────────────
    print("\n" + "="*80)
    print("                      ONNX TO TFLITE CONVERSION GUIDE")
    print("="*80)
    print("Once ONNX files are generated, they can be easily compiled to TensorFlow Lite (.tflite)")
    print("using standard Python conversion libraries. Follow these commands:")
    print("\n1. Install ONNX-to-TensorFlow conversion utilities:")
    print("   pip install onnx-tf tensorflow")
    print("\n2. Convert ONNX models to TensorFlow SavedModel format:")
    print("   onnx-tf convert -i backend/models/onnx_export/pose_mlp.onnx -o backend/models/onnx_export/pose_mlp_saved_model")
    print("   onnx-tf convert -i backend/models/onnx_export/scene_net.onnx -o backend/models/onnx_export/scene_saved_model")
    print("\n3. Compile to optimized & quantized .tflite files using TFLiteConverter (Python API):")
    print("   ---------------------------------------------------------------------------------")
    print("   import tensorflow as tf")
    print("   ")
    print("   # Compile PoseMLP (Keypoint Classifier - ~150 KB)")
    print("   converter = tf.lite.TFLiteConverter.from_saved_model('backend/models/onnx_export/pose_mlp_saved_model')")
    print("   converter.optimizations = [tf.lite.Optimize.DEFAULT]  # Quantization")
    print("   tflite_model = converter.convert()")
    print("   with open('mobile_app/assets/models/pose_mlp.tflite', 'wb') as f:")
    print("       f.write(tflite_model)")
    print("   ")
    print("   # Compile SceneNet (ResNet-34 - ~15 MB)")
    print("   converter = tf.lite.TFLiteConverter.from_saved_model('backend/models/onnx_export/scene_saved_model')")
    print("   converter.optimizations = [tf.lite.Optimize.DEFAULT]")
    print("   tflite_model = converter.convert()")
    print("   with open('mobile_app/assets/models/scene_net.tflite', 'wb') as f:")
    print("       f.write(tflite_model)")
    print("   ---------------------------------------------------------------------------------")
    print("="*80 + "\n")


if __name__ == "__main__":
    export_models_to_onnx()
