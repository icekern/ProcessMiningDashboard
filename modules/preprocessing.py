"""
Preprocessing Module for Process Mining Dashboard.
Implements data filtering, cleaning, and case generation.
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
import random


class DataPreprocessor:
    """
    Data preprocessing for event logs.
    Implements filtering, cleaning, and synthetic case generation.
    """
    
    def __init__(self, df: pd.DataFrame = None):
        """
        Initialize the preprocessor.
        
        Args:
            df: Optional initial DataFrame
        """
        self.original_df = df.copy() if df is not None else None
        self.processed_df = df.copy() if df is not None else None
        self.preprocessing_log = []
    
    def set_data(self, df: pd.DataFrame):
        """Set the data to be processed."""
        self.original_df = df.copy()
        self.processed_df = df.copy()
        self.preprocessing_log = [f"Loaded {len(df)} events"]

    def load_data(self, filepath: str) -> pd.DataFrame:
        """
        Load data from CSV file.
        DEPRECATED: Use ProcessMiningEngine.load_csv instead for robust loading.
        This is kept for compatibility but forwards to a simple pandas read.
        """
        self.original_df = pd.read_csv(filepath)
        self.processed_df = self.original_df.copy()
        self.preprocessing_log.append(f"Loaded {len(self.original_df)} events")
        return self.processed_df
    
    def filter_by_activity(self, activities: List[str], exclude: bool = False) -> pd.DataFrame:
        """
        Filter events by activity names.
        
        Args:
            activities: List of activity names to filter
            exclude: If True, exclude these activities; if False, include only these
            
        Returns:
            Filtered DataFrame
        """
        activity_col = 'label' if 'label' in self.processed_df.columns else 'activity'
        
        if exclude:
            mask = ~self.processed_df[activity_col].isin(activities)
            action = "Excluded"
        else:
            mask = self.processed_df[activity_col].isin(activities)
            action = "Included only"
        
        before_count = len(self.processed_df)
        self.processed_df = self.processed_df[mask].reset_index(drop=True)
        after_count = len(self.processed_df)
        
        self.preprocessing_log.append(
            f"{action} activities {activities}: {before_count} → {after_count} events"
        )
        
        return self.processed_df
    
    def filter_by_time_range(self, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """
        Filter events by time range.
        
        Args:
            start_date: Start date string (YYYY-MM-DD)
            end_date: End date string (YYYY-MM-DD)
            
        Returns:
            Filtered DataFrame
        """
        if 'timestamp' not in self.processed_df.columns:
            return self.processed_df
        
        before_count = len(self.processed_df)
        
        if start_date:
            start = pd.to_datetime(start_date)
            self.processed_df = self.processed_df[self.processed_df['timestamp'] >= start]
        
        if end_date:
            end = pd.to_datetime(end_date)
            self.processed_df = self.processed_df[self.processed_df['timestamp'] <= end]
        
        self.processed_df = self.processed_df.reset_index(drop=True)
        after_count = len(self.processed_df)
        
        self.preprocessing_log.append(
            f"Filtered by time range {start_date} to {end_date}: {before_count} → {after_count} events"
        )
        
        return self.processed_df
    
    def remove_null_activities(self) -> pd.DataFrame:
        """
        Remove events with null or 'None' activities.
        
        Returns:
            Cleaned DataFrame
        """
        activity_col = 'label' if 'label' in self.processed_df.columns else 'activity'
        
        before_count = len(self.processed_df)
        
        # Remove null values
        self.processed_df = self.processed_df[self.processed_df[activity_col].notna()]
        
        # Remove 'None' string values
        self.processed_df = self.processed_df[self.processed_df[activity_col] != 'None']
        
        self.processed_df = self.processed_df.reset_index(drop=True)
        after_count = len(self.processed_df)
        
        self.preprocessing_log.append(
            f"Removed null/None activities: {before_count} → {after_count} events"
        )
        
        return self.processed_df
    
    def remove_duplicates(self) -> pd.DataFrame:
        """
        Remove duplicate events.
        
        Returns:
            Cleaned DataFrame
        """
        before_count = len(self.processed_df)
        self.processed_df = self.processed_df.drop_duplicates().reset_index(drop=True)
        after_count = len(self.processed_df)
        
        self.preprocessing_log.append(
            f"Removed duplicates: {before_count} → {after_count} events"
        )
        
        return self.processed_df
    
    def generalize_activities(self, mapping: Dict[str, str] = None) -> pd.DataFrame:
        """
        Generalize activity names by removing numeric suffixes or applying mapping.
        
        Args:
            mapping: Optional dictionary mapping original activity names to generalized names
            
        Returns:
            DataFrame with generalized activity names
        """
        activity_col = 'label' if 'label' in self.processed_df.columns else 'activity'
        
        if mapping:
            self.processed_df[activity_col] = self.processed_df[activity_col].map(
                lambda x: mapping.get(x, x)
            )
        else:
            # Remove numeric suffixes (e.g., "Cabinet_67" -> "Cabinet")
            import re
            self.processed_df[activity_col] = self.processed_df[activity_col].apply(
                lambda x: re.sub(r'_\d+$', '', str(x)) if pd.notna(x) else x
            )
        
        self.preprocessing_log.append("Generalized activity names")
        
        return self.processed_df
    
    def generate_synthetic_cases(self, num_cases: int = 10, 
                                  activities_per_case: Tuple[int, int] = (5, 15)) -> pd.DataFrame:
        """
        Generate synthetic cases based on existing activity patterns.
        
        Args:
            num_cases: Number of synthetic cases to generate
            activities_per_case: Tuple of (min, max) activities per case
            
        Returns:
            DataFrame with additional synthetic cases
        """
        activity_col = 'label' if 'label' in self.processed_df.columns else 'activity'
        
        # Get activity distribution
        activity_probs = self.processed_df[activity_col].value_counts(normalize=True)
        activities = activity_probs.index.tolist()
        probs = activity_probs.values.tolist()
        
        synthetic_events = []
        base_time = datetime.now()
        
        for case_num in range(num_cases):
            case_id = f"SYNTHETIC_{case_num:04d}"
            num_activities = random.randint(activities_per_case[0], activities_per_case[1])
            
            for event_num in range(num_activities):
                activity = random.choices(activities, weights=probs, k=1)[0]
                timestamp = base_time + timedelta(
                    days=case_num, 
                    hours=event_num,
                    minutes=random.randint(0, 59)
                )
                
                event = {
                    'timestamp': timestamp,
                    'activity': activity,
                    'sensor': f"synthetic_sensor_{random.randint(1, 100)}",
                    'status': 'ON',
                    activity_col: activity,
                    'case_id': case_id
                }
                synthetic_events.append(event)
        
        synthetic_df = pd.DataFrame(synthetic_events)
        self.processed_df = pd.concat([self.processed_df, synthetic_df], ignore_index=True)
        
        self.preprocessing_log.append(
            f"Generated {num_cases} synthetic cases with {len(synthetic_events)} events"
        )
        
        return self.processed_df
    
    def get_statistics(self) -> Dict:
        """
        Get statistics about the current processed data.
        
        Returns:
            Dictionary with statistics
        """
        activity_col = 'label' if 'label' in self.processed_df.columns else 'activity'
        
        stats = {
            'total_events': len(self.processed_df),
            'unique_activities': self.processed_df[activity_col].nunique(),
            'null_count': self.processed_df[activity_col].isna().sum(),
            'activity_distribution': self.processed_df[activity_col].value_counts().to_dict()
        }
        
        if 'timestamp' in self.processed_df.columns:
            stats['time_range'] = {
                'start': str(self.processed_df['timestamp'].min()),
                'end': str(self.processed_df['timestamp'].max())
            }
        
        return stats
    
    def get_preprocessing_log(self) -> List[str]:
        """Get the preprocessing operation log."""
        return self.preprocessing_log
    
    def reset(self):
        """Reset to original data."""
        if self.original_df is not None:
            self.processed_df = self.original_df.copy()
            self.preprocessing_log = ["Reset to original data"]
    
    def save_processed_data(self, filepath: str) -> str:
        """
        Save processed data to file.
        
        Args:
            filepath: Output file path
            
        Returns:
            Path to saved file
        """
        self.processed_df.to_csv(filepath, index=False)
        self.preprocessing_log.append(f"Saved processed data to {filepath}")
        return filepath
