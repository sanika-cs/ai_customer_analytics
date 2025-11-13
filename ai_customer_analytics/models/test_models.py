#!/usr/bin/env python3
"""
Utility script to help extract and test models from Jupyter notebooks
Run this script after training your models to verify they work correctly
"""

import pickle
import numpy as np
import os
import sys

def test_segmentation_models(model_path, scaler_path):
    """Test segmentation models"""
    print("\n" + "="*60)
    print("Testing Segmentation Models")
    print("="*60)
    
    try:
        # Load models
        with open(model_path, 'rb') as f:
            kmeans = pickle.load(f)
        print(f"✓ KMeans model loaded from: {model_path}")
        
        with open(scaler_path, 'rb') as f:
            scaler = pickle.load(f)
        print(f"✓ Scaler loaded from: {scaler_path}")
        
        # Test prediction with sample data
        sample_features = np.array([[
            50000.0,  # Total invoice amount
            85.5,     # Paid ratio
            5.2,      # Average payment delay
            2         # Total overdue invoices
        ]])
        
        print("\nTest Features:")
        print(f"  Total Invoice Amount: {sample_features[0][0]}")
        print(f"  Paid Ratio: {sample_features[0][1]}%")
        print(f"  Avg Payment Delay: {sample_features[0][2]} days")
        print(f"  Overdue Invoices: {sample_features[0][3]}")
        
        # Scale and predict
        features_scaled = scaler.transform(sample_features)
        segment = kmeans.predict(features_scaled)[0]
        
        print(f"\n✓ Prediction successful: Segment {segment}")
        print(f"  Cluster centers: {kmeans.n_clusters}")
        
        return True
        
    except Exception as e:
        print(f"\n✗ Error testing segmentation models: {str(e)}")
        return False


def test_risk_model(model_path):
    """Test risk scoring model"""
    print("\n" + "="*60)
    print("Testing Risk Scoring Model")
    print("="*60)
    
    try:
        # Load model
        with open(model_path, 'rb') as f:
            risk_model = pickle.load(f)
        print(f"✓ Risk model loaded from: {model_path}")
        
        # Test prediction with sample data
        sample_features = np.array([[
            50000.0,  # Total invoice amount
            7500.0,   # Total pending amount
            15.0,     # Pending ratio
            12.5,     # Average days overdue
            8.3,      # Average payment delay
            3         # Total overdue invoices
        ]])
        
        print("\nTest Features:")
        print(f"  Total Invoice Amount: {sample_features[0][0]}")
        print(f"  Total Pending Amount: {sample_features[0][1]}")
        print(f"  Pending Ratio: {sample_features[0][2]}%")
        print(f"  Avg Days Overdue: {sample_features[0][3]}")
        print(f"  Avg Payment Delay: {sample_features[0][4]}")
        print(f"  Overdue Invoices: {sample_features[0][5]}")
        
        # Predict
        risk_proba = risk_model.predict_proba(sample_features)[0]
        
        print(f"\n✓ Prediction successful")
        print(f"  Risk Probability: {risk_proba[1]*100:.2f}%")
        print(f"  Safe Probability: {risk_proba[0]*100:.2f}%")
        
        # Determine risk level
        risk_pct = risk_proba[1] * 100
        if risk_pct >= 70:
            level = "High"
        elif risk_pct >= 40:
            level = "Medium"
        else:
            level = "Low"
        print(f"  Risk Level: {level}")
        
        return True
        
    except Exception as e:
        print(f"\n✗ Error testing risk model: {str(e)}")
        return False


def check_model_compatibility():
    """Check if models are compatible with the expected format"""
    print("\n" + "="*60)
    print("Model Compatibility Check")
    print("="*60)
    
    # Check required packages
    try:
        import sklearn
        print(f"✓ scikit-learn version: {sklearn.__version__}")
    except ImportError:
        print("✗ scikit-learn not installed")
        return False
    
    try:
        import numpy as np
        print(f"✓ numpy version: {np.__version__}")
    except ImportError:
        print("✗ numpy not installed")
        return False
    
    return True


def main():
    """Main function"""
    print("\n" + "="*60)
    print("Customer Payment Analytics - Model Testing Utility")
    print("="*60)
    
    # Check compatibility
    if not check_model_compatibility():
        print("\n✗ Missing required packages. Install them first:")
        print("  pip install scikit-learn numpy")
        sys.exit(1)
    
    # Get model paths
    base_path = os.path.dirname(os.path.abspath(__file__))
    
    # Segmentation models
    kmeans_path = os.path.join(base_path, "customer_segment_payment_kmeans.pkl")
    scaler_path = os.path.join(base_path, "scaler_payment.pkl")
    
    # Risk model
    risk_path = os.path.join(base_path, "customer_risk_score_pipeline.pkl")
    
    # Test segmentation
    seg_success = False
    if os.path.exists(kmeans_path) and os.path.exists(scaler_path):
        seg_success = test_segmentation_models(kmeans_path, scaler_path)
    else:
        print("\n⚠ Segmentation models not found:")
        if not os.path.exists(kmeans_path):
            print(f"  Missing: {kmeans_path}")
        if not os.path.exists(scaler_path):
            print(f"  Missing: {scaler_path}")
    
    # Test risk scoring
    risk_success = False
    if os.path.exists(risk_path):
        risk_success = test_risk_model(risk_path)
    else:
        print("\n⚠ Risk scoring model not found:")
        print(f"  Missing: {risk_path}")
    
    # Summary
    print("\n" + "="*60)
    print("Summary")
    print("="*60)
    if seg_success and risk_success:
        print("✓ All models are working correctly!")
        print("\nYou can now use the Customer Payment Analytics app.")
    elif seg_success or risk_success:
        print("⚠ Some models are missing or not working.")
        print("\nThe app will work partially. Add missing models for full functionality.")
    else:
        print("✗ No models found or all tests failed.")
        print("\nPlease add your trained models to this directory:")
        print(f"  {base_path}")
        print("\nRequired files:")
        print("  - customer_segment_payment_kmeans.pkl")
        print("  - scaler_payment.pkl")
        print("  - customer_risk_score_pipeline.pkl")
    
    print("\n" + "="*60)


if __name__ == "__main__":
    main()