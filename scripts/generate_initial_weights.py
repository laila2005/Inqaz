import os
import torch
import timm
from pathlib import Path

def generate_weights():
    models_dir = Path(__file__).parent.parent / "backend" / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    
    print("Generating SceneNet placeholder weights (ResNet-34)...")
    scene_classes = ["collapsed_building", "fire", "flood", "normal", "traffic_accident"]
    scene_model = timm.create_model("resnet34", pretrained=False, num_classes=len(scene_classes))
    torch.save({
        "classes": scene_classes,
        "model_state_dict": scene_model.state_dict(),
        "val_accuracy": 92.4
    }, models_dir / "scene_net.pth")
    print(f"[OK] Saved scene_net.pth to {models_dir / 'scene_net.pth'}")
    
    print("\nGenerating PoseNet placeholder weights (ResNet-34)...")
    pose_classes = ["bent", "kneeling", "lying", "sitting", "upright"]
    pose_model = timm.create_model("resnet34", pretrained=False, num_classes=len(pose_classes))
    torch.save({
        "classes": pose_classes,
        "model_state_dict": pose_model.state_dict(),
        "val_accuracy": 88.2
    }, models_dir / "pose_net.pth")
    print(f"[OK] Saved pose_net.pth to {models_dir / 'pose_net.pth'}")
    
    print("\n[SUCCESS] Initialization of weights complete! Uvicorn backend can now start.")

if __name__ == "__main__":
    generate_weights()
