#!/bin/bash

echo "📌 Activating Frappe bench environment..."
source ../env/bin/activate

echo "📦 Installing exact dependencies..."
pip install --upgrade pip
pip install numpy==2.1.3 pandas==2.2.3 scikit-learn==1.6.1

echo "✅ Saving to requirements.txt..."
echo -e "numpy==2.1.3\npandas==2.2.3\nscikit-learn==1.6.1" > requirements.txt

echo "🔄 Restarting bench..."
bench restart

echo "🚀 Setup Complete!"
