"""
Inqaz Edge-AI Exporter: PyTorch to ONNX / TFLite Pipeline

This script loads the active PyTorch model checkpoints (SceneNet and PoseMLP)
and exports them to the standard ONNX format. It also provides the exact
compilation commands to convert the resulting ONNX files into optimized, quantized
TensorFlow Lite (.tflite) formats for use directly within the mobile application.

Prerequisites:
    pip install torch torchvision timm onnx onnxruntime
"""

import os
import json
import torch
import torch.nn as nn
from pathlib import Path

# ── Import PoseMLP ────────────────────────────────────────────────────────────
# Inline copy of the model definition to prevent import mismatches
class PoseMLP(nn.Module):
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
        # Flatten input: batch_size x 17 x 2 -> batch_size x 34
        x = x.view(x.size(0), -1)
        return self.network(x)


def export_models_to_onnx():
    print("="*80)
    print("              INQAZ MODEL EXPORTER: PYTORCH TO ONNX PIPELINE")
    print("="*80)
    
    # Paths setup
    base_dir = Path(__file__).parent.parent
    models_dir = base_dir / "backend" / "models"
    output_dir = base_dir / "backend" / "models" / "onnx_export"
    output_dir.mkdir(exist_ok=True, parents=True)
    
    scene_checkpoint_path = models_dir / "scene_net.pth"
    pose_checkpoint_path = models_dir / "pose_net.pth"
    
    # ── 1. Export PoseMLP to ONNX ─────────────────────────────────────────────
    if pose_checkpoint_path.exists():
        print(f"\n[1/2] Loading PoseMLP PyTorch checkpoint: {pose_checkpoint_path.name}")
        try:
            # We initialize the model with eval mode
            pose_model = PoseMLP(input_dim=34, num_classes=5)
            # Standard load (PoseMLP was trained directly as state_dict or structure)
            checkpoint = torch.load(pose_checkpoint_path, map_location="cpu")
            
            # Load weights
            if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
                pose_model.load_state_dict(checkpoint["model_state_dict"])
            elif isinstance(checkpoint, dict):
                pose_model.load_state_dict(checkpoint)
            else:
                pose_model = checkpoint
                
            pose_model.eval()
            
            # Create a dummy input representing 17 2D joints (1 batch, 34 flattened values)
            dummy_pose_input = torch.randn(1, 34)
            pose_onnx_path = output_dir / "pose_net.onnx"
            
            print(f"      Exporting PoseMLP to: {pose_onnx_path.relative_to(base_dir)}")
            torch.onnx.export(
                pose_model,
                dummy_pose_input,
                str(pose_onnx_path),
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
    else:
        print(f"\n[1/2] PoseMLP checkpoint not found at {pose_checkpoint_path}. Skipping.")

    # ── 2. Export SceneNet (ResNet-34) to ONNX ────────────────────────────────
    if scene_checkpoint_path.exists():
        print(f"\n[2/2] Loading SceneNet PyTorch checkpoint: {scene_checkpoint_path.name}")
        try:
            import timm
            checkpoint = torch.load(scene_checkpoint_path, map_location="cpu")
            classes = checkpoint.get("classes", ["fire", "collapsed_building", "traffic_accident", "flood", "normal"])
            num_classes = len(classes)
            
            scene_model = timm.create_model("resnet34", pretrained=False, num_classes=num_classes)
            scene_model.load_state_dict(checkpoint["model_state_dict"])
            scene_model.eval()
            
            # Create a dummy input representing a 224x224 RGB image (1 batch, 3 channels, 224 width, 224 height)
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
        print(f"\n[2/2] SceneNet checkpoint not found at {scene_checkpoint_path}. Skipping.")

    # ── Compilation & Conversion Guidelines ───────────────────────────────────
    print("\n" + "="*80)
    print("                      ONNX TO TFLITE CONVERSION GUIDE")
    print("="*80)
    print("Once ONNX files are generated, they can be easily compiled to TensorFlow Lite (.tflite)")
    print("using standard Python conversion libraries. Follow these commands:")
    print("\n1. Install ONNX-to-TensorFlow conversion utilities:")
    print("   pip install onnx-tf tensorflow")
    print("\n2. Convert ONNX models to TensorFlow SavedModel format:")
    print("   onnx-tf convert -i backend/models/onnx_export/pose_net.onnx -o backend/models/onnx_export/pose_saved_model")
    print("   onnx-tf convert -i backend/models/onnx_export/scene_net.onnx -o backend/models/onnx_export/scene_saved_model")
    print("\n3. Compile to optimized & quantized .tflite files using TFLiteConverter (Python API):")
    print("   ---------------------------------------------------------------------------------")
    print("   import tensorflow as tf")
    print("   ")
    print("   # Compile PoseMLP")
    print("   converter = tf.lite.TFLiteConverter.from_saved_model('backend/models/onnx_export/pose_saved_model')")
    print("   converter.optimizations = [tf.lite.Optimize.DEFAULT]  # Post-training quantization")
    print("   tflite_model = converter.convert()")
    print("   with open('mobile_app/assets/models/pose_net.tflite', 'wb') as f:")
    print("       f.write(tflite_model)")
    print("   ")
    print("   # Compile SceneNet (ResNet-34)")
    print("   converter = tf.lite.TFLiteConverter.from_saved_model('backend/models/onnx_export/scene_saved_model')")
    print("   converter.optimizations = [tf.lite.Optimize.DEFAULT]")
    print("   tflite_model = converter.convert()")
    print("   with open('mobile_app/assets/models/scene_net.tflite', 'wb') as f:")
    print("       f.write(tflite_model)")
    print("   ---------------------------------------------------------------------------------")
    print("="*80 + "\n")


if __name__ == "__main__":
    export_models_to_onnx()
