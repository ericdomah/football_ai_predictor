"""
Test script to verify ML backend is working
"""

import requests
import json

BACKEND_URL = 'http://localhost:5000'

def test_endpoint(name, url, method='GET', data=None):
    """Test an endpoint"""
    print(f"\n{'='*60}")
    print(f"Testing: {name}")
    print(f"URL: {url}")
    print('='*60)
    
    try:
        if method == 'GET':
            response = requests.get(url, timeout=5)
        elif method == 'POST':
            response = requests.post(url, json=data, timeout=5)
        
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            print("✅ SUCCESS!")
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)[:500]}...")
        else:
            print("❌ FAILED!")
            print(f"Error: {response.text}")
        
        return response.status_code == 200
    
    except Exception as e:
        print(f"❌ ERROR: {e}")
        return False

def main():
    print("\n" + "="*60)
    print("🧪 TESTING ML BACKEND ENDPOINTS")
    print("="*60)
    
    # Test 1: Root endpoint
    test_endpoint(
        "Root",
        f"{BACKEND_URL}/"
    )
    
    # Test 2: Health check
    test_endpoint(
        "Health Check",
        f"{BACKEND_URL}/health"
    )
    
    # Test 3: API Status
    test_endpoint(
        "API Status",
        f"{BACKEND_URL}/api/status"
    )
    
    # Test 4: Get Teams
    test_endpoint(
        "Get Teams (Premier League 2024)",
        f"{BACKEND_URL}/api/teams?league=39&season=2024"
    )
    
    # Test 5: Prediction (example)
    print("\n⚠️  Prediction test requires valid team IDs from your league")
    print("   Skipping for now. You can test this from the UI.")
    
    print("\n" + "="*60)
    print("✅ TESTING COMPLETE!")
    print("="*60)
    print("\nIf all tests passed, your backend is working correctly!")
    print("Now open the HTML file or start React app to use the UI.")

if __name__ == '__main__':
    main()