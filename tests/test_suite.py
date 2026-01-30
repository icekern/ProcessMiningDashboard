
import unittest
import pandas as pd
import pm4py
import os
import shutil
import json
from app import app
from modules.process_mining import ProcessMiningEngine
from modules.preprocessing import DataPreprocessor
from modules.ltl_verification import LTLVerifier
from modules.anomaly_detection import AnomalyDetector

class TestProcessMiningDashboard(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        # Create a dummy CSV file for testing
        cls.test_csv = 'test_data.csv'
        with open(cls.test_csv, "w") as f:
             f.write("case_id,activity,timestamp\n")
             f.write("1,A,2023-01-01 10:00:00\n")
             f.write("1,B,2023-01-01 11:00:00\n")
             f.write("1,C,2023-01-01 12:00:00\n")
             f.write("2,A,2023-01-01 10:00:00\n")
             f.write("2,B,2023-01-01 11:01:00\n") 
             # Duplicate event for testing
             f.write("2,B,2023-01-01 11:01:00\n")

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.test_csv):
            os.remove(cls.test_csv)
        if os.path.exists('test_output_viz.png'):
            os.remove('test_output_viz.png')

    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.pm_engine = ProcessMiningEngine()

    def test_01_load_csv_robustness(self):
        """Test loading the CSV properly"""
        summary = self.pm_engine.load_csv(self.test_csv)
        self.assertEqual(summary['total_events'], 6) # 6 lines of data
        self.assertEqual(summary['unique_cases'], 2)
        self.assertEqual(summary['unique_activities'], 3)

    def test_02_preprocessing(self):
        """Test the preprocessing module integration"""
        # Load data first
        self.pm_engine.load_csv(self.test_csv)
        df = pm4py.convert_to_dataframe(self.pm_engine.log)
        
        preprocessor = DataPreprocessor(df)
        
        # Test duplicate removal
        preprocessor.remove_duplicates()
        self.assertEqual(len(preprocessor.processed_df), 5, "Should remove 1 duplicate")
        
    def test_03_discovery(self):
        """Test process discovery algorithms"""
        self.pm_engine.load_csv(self.test_csv)
        
        # Inductive
        res = self.pm_engine.run_inductive_miner()
        self.assertIn('visualization', res)
        self.assertIn('metrics', res)
        
        # Heuristics
        res = self.pm_engine.run_heuristics_miner()
        self.assertIn('visualization', res)

    def test_04_ltl_verification(self):
        """Test LTL verification logic"""
        self.pm_engine.load_csv(self.test_csv)
        verifier = LTLVerifier(self.pm_engine.log)
        
        # Response: A -> F(B) should be true for both cases
        res = verifier.verify_response_pattern("A", "B")
        self.assertTrue(res['satisfied'])
        
        # Precedence: B requires A before
        res = verifier.verify_precedence_pattern("A", "B")
        self.assertTrue(res['satisfied'])

    def test_05_anomaly_detection(self):
        """Test anomaly detection"""
        self.pm_engine.load_csv(self.test_csv)
        detector = AnomalyDetector(self.pm_engine.log)
        
        # We manually added a duplicate B in case 2, but trace lengths are similar
        res = detector.detect_unusual_trace_lengths(threshold_std=0.1) 
        # Case 1 has 3 events, Case 2 has 3 events (after dedup/cleaning usually). 
        # But raw log has 3 in case 1, 3 in case 2 (duplicate 2,B is separate event? No, 6 lines total)
        # Case 1: A, B, C (3)
        # Case 2: A, B, B (3) -- wait, duplicated B
        # Let's see what happens.
        
        results = detector.detect_all_anomalies()
        self.assertIsInstance(results, list)

    def test_06_api_flow(self):
        """Test the full API flow"""
        # Upload
        with open(self.test_csv, 'rb') as f:
            resp = self.app.post('/api/upload', data={'file': f}, content_type='multipart/form-data')
            self.assertEqual(resp.status_code, 200)
            
        # Verify uploaded
        data = json.loads(resp.data)
        self.assertTrue(data['success'])
        
        # Run preprocessing via API
        resp = self.app.post('/api/preprocess', json={'filter_duplicates': True})
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.data)
        self.assertTrue(data['success'])
        self.assertIn("removed duplicates", data['message'])
        
        # Run discovery via API
        resp = self.app.post('/api/analyze', json={'algorithm': 'inductive'})
        self.assertEqual(resp.status_code, 200)

if __name__ == '__main__':
    unittest.main()
