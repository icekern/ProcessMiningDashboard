"""
Anomaly Detection Module for Process Mining Dashboard.
Implements anomaly detection and prediction capabilities.
"""
import pm4py
import pandas as pd
import numpy as np
from typing import List, Dict, Tuple, Optional
from collections import Counter, defaultdict
import json


def get_activity_name(event):
    """Safely extract activity name from a pm4py event."""
    if hasattr(event, 'get'):
        return event.get('concept:name', str(event))
    elif isinstance(event, dict):
        return event.get('concept:name', str(event))
    else:
        return str(event)

class AnomalyDetector:
    """
    Anomaly detection for process mining.
    Detects unusual patterns, bottlenecks, and deviations from expected behavior.
    """
    
    def __init__(self, log=None):
        """
        Initialize the anomaly detector.
        
        Args:
            log: PM4Py event log
        """
        self.log = log
        self.baseline_patterns = {}
        self.detected_anomalies = []
    
    def set_log(self, log):
        """Set the event log."""
        self.log = log
        self._build_baseline()
    
    def _build_baseline(self):
        """Build baseline patterns from the log."""
        if self.log is None:
            return
        
        # Build activity frequency baseline
        activity_counts = Counter()
        trace_lengths = []
        activity_sequences = []
        
        for trace in self.log:
            activities = [get_activity_name(event) for event in trace]
            
            trace_lengths.append(len(activities))
            activity_counts.update(activities)
            
            # Store bigrams (activity pairs)
            for i in range(len(activities) - 1):
                activity_sequences.append((activities[i], activities[i+1]))
        
        self.baseline_patterns = {
            'activity_frequency': dict(activity_counts),
            'avg_trace_length': np.mean(trace_lengths) if trace_lengths else 0,
            'std_trace_length': np.std(trace_lengths) if trace_lengths else 0,
            'common_sequences': Counter(activity_sequences).most_common(20)
        }
    
    def detect_unusual_trace_lengths(self, threshold_std: float = 2.0) -> Dict:
        """
        Detect traces with unusual lengths.
        
        Args:
            threshold_std: Number of standard deviations for threshold
            
        Returns:
            Detection result with anomalous traces
        """
        if self.log is None:
            return {'error': 'No log loaded'}
        
        avg_len = self.baseline_patterns.get('avg_trace_length', 0)
        std_len = self.baseline_patterns.get('std_trace_length', 1)
        
        anomalies = []
        for trace in self.log:
            trace_len = len(trace)
            z_score = abs(trace_len - avg_len) / std_len if std_len > 0 else 0
            
            if z_score > threshold_std:
                anomalies.append({
                    'trace_id': trace.attributes.get('concept:name', 'Unknown'),
                    'length': trace_len,
                    'z_score': round(z_score, 2),
                    'deviation': 'too_short' if trace_len < avg_len else 'too_long'
                })
        
        return {
            'type': 'Unusual Trace Length',
            'description': f'Traces with length more than {threshold_std}σ from average ({avg_len:.1f})',
            'total_traces': len(self.log),
            'anomalous_traces': len(anomalies),
            'anomaly_rate': round(len(anomalies) / len(self.log) * 100, 2) if self.log is not None and len(self.log) > 0 else 0,
            'anomalies': anomalies[:20]  # Limit to first 20
        }
    
    def detect_rare_activities(self, threshold_pct: float = 1.0) -> Dict:
        """
        Detect rare activities that occur infrequently.
        
        Args:
            threshold_pct: Percentage threshold for rare activities
            
        Returns:
            Detection result with rare activities
        """
        if self.log is None:
            return {'error': 'No log loaded'}
        
        activity_freq = self.baseline_patterns.get('activity_frequency', {})
        total_events = sum(activity_freq.values())
        
        rare_activities = []
        for activity, count in activity_freq.items():
            pct = (count / total_events * 100) if total_events > 0 else 0
            if pct < threshold_pct:
                rare_activities.append({
                    'activity': activity,
                    'count': count,
                    'percentage': round(pct, 3)
                })
        
        # Sort by count
        rare_activities.sort(key=lambda x: x['count'])
        
        return {
            'type': 'Rare Activities',
            'description': f'Activities occurring in less than {threshold_pct}% of events',
            'total_activities': len(activity_freq),
            'rare_activities_count': len(rare_activities),
            'rare_activities': rare_activities[:20]
        }
    
    def detect_unusual_sequences(self, min_support: int = 2) -> Dict:
        """
        Detect unusual activity sequences that rarely occur.
        
        Args:
            min_support: Minimum occurrence count for a sequence to be considered normal
            
        Returns:
            Detection result with unusual sequences
        """
        if self.log is None:
            return {'error': 'No log loaded'}
        
        sequence_counter = Counter()
        
        for trace in self.log:
            activities = [get_activity_name(event) for event in trace]
            for i in range(len(activities) - 1):
                sequence_counter[(activities[i], activities[i+1])] += 1
        
        unusual_sequences = []
        for sequence, count in sequence_counter.items():
            if count < min_support:
                unusual_sequences.append({
                    'from_activity': sequence[0],
                    'to_activity': sequence[1],
                    'count': count
                })
        
        # Sort by count
        unusual_sequences.sort(key=lambda x: x['count'])
        
        return {
            'type': 'Unusual Sequences',
            'description': f'Activity transitions occurring less than {min_support} times',
            'total_unique_sequences': len(sequence_counter),
            'unusual_sequences_count': len(unusual_sequences),
            'unusual_sequences': unusual_sequences[:20]
        }
    
    def detect_time_anomalies(self, threshold_hours: float = 24.0) -> Dict:
        """
        Detect unusual time gaps between events.
        
        Args:
            threshold_hours: Maximum expected time gap in hours
            
        Returns:
            Detection result with time anomalies
        """
        if self.log is None:
            return {'error': 'No log loaded'}
        
        anomalies = []
        
        for trace in self.log:
            events = list(trace)
            for i in range(1, len(events)):
                prev_time = events[i-1].get('time:timestamp')
                curr_time = events[i].get('time:timestamp')
                
                if prev_time and curr_time:
                    time_diff = (curr_time - prev_time).total_seconds() / 3600  # Hours
                    
                    if time_diff > threshold_hours:
                        anomalies.append({
                            'trace_id': trace.attributes.get('concept:name', 'Unknown'),
                            'from_activity': events[i-1].get('concept:name'),
                            'to_activity': events[i].get('concept:name'),
                            'time_gap_hours': round(time_diff, 2)
                        })
        
        return {
            'type': 'Time Gap Anomalies',
            'description': f'Event pairs with time gap > {threshold_hours} hours',
            'anomalies_count': len(anomalies),
            'anomalies': anomalies[:20]
        }
    
    def detect_all_anomalies(self) -> List[Dict]:
        """
        Run all anomaly detection methods.
        
        Returns:
            List of all detection results
        """
        results = []
        
        results.append(self.detect_unusual_trace_lengths())
        results.append(self.detect_rare_activities())
        results.append(self.detect_unusual_sequences())
        results.append(self.detect_time_anomalies())
        
        self.detected_anomalies = results
        return results
    
    def get_anomaly_summary(self) -> Dict:
        """
        Get a summary of all detected anomalies.
        
        Returns:
            Summary dictionary
        """
        if not self.detected_anomalies:
            self.detect_all_anomalies()
        
        total_anomalies = 0
        for result in self.detected_anomalies:
            if 'anomalous_traces' in result:
                total_anomalies += result['anomalous_traces']
            elif 'anomalies_count' in result:
                total_anomalies += result['anomalies_count']
            elif 'rare_activities_count' in result:
                total_anomalies += result['rare_activities_count']
            elif 'unusual_sequences_count' in result:
                total_anomalies += result['unusual_sequences_count']
        
        return {
            'total_anomaly_types': len(self.detected_anomalies),
            'total_anomalies_found': total_anomalies,
            'detection_summary': [
                {
                    'type': r.get('type'),
                    'count': r.get('anomalous_traces', r.get('anomalies_count', 
                             r.get('rare_activities_count', r.get('unusual_sequences_count', 0))))
                }
                for r in self.detected_anomalies
            ]
        }


class ActivityPredictor:
    """
    Simple activity prediction based on Markov chains.
    Predicts the next likely activity based on current state.
    """
    
    def __init__(self):
        """Initialize the predictor."""
        self.transition_matrix = defaultdict(lambda: defaultdict(int))
        self.activity_counts = Counter()
    
    def train(self, log):
        """
        Train the predictor on an event log.
        
        Args:
            log: PM4Py event log
        """
        # Reset the model
        self.transition_matrix = defaultdict(lambda: defaultdict(int))
        self.activity_counts = Counter()
        
        for trace in log:
            activities = [get_activity_name(event) for event in trace]
            
            for i in range(len(activities) - 1):
                self.transition_matrix[activities[i]][activities[i+1]] += 1
            
            # Use a list to update Counter, not individual strings
            for act in activities:
                self.activity_counts[act] += 1
    
    def predict_next(self, current_activity: str, top_k: int = 3) -> List[Dict]:
        """
        Predict the next activity.
        
        Args:
            current_activity: Current activity name
            top_k: Number of predictions to return
            
        Returns:
            List of predictions with probabilities
        """
        if current_activity not in self.transition_matrix:
            # Return most common activities
            return [
                {'activity': act, 'probability': count / sum(self.activity_counts.values())}
                for act, count in self.activity_counts.most_common(top_k)
            ]
        
        transitions = self.transition_matrix[current_activity]
        total = sum(transitions.values())
        
        predictions = []
        for activity, count in sorted(transitions.items(), key=lambda x: -x[1])[:top_k]:
            predictions.append({
                'activity': activity,
                'probability': round(count / total, 4),
                'count': count
            })
        
        return predictions
    
    def predict_sequence(self, start_activity: str, length: int = 5) -> List[str]:
        """
        Predict a sequence of activities.
        
        Args:
            start_activity: Starting activity
            length: Length of sequence to predict
            
        Returns:
            List of predicted activities
        """
        sequence = [start_activity]
        current = start_activity
        
        for _ in range(length - 1):
            predictions = self.predict_next(current, top_k=1)
            if not predictions:
                break
            next_activity = predictions[0]['activity']
            sequence.append(next_activity)
            current = next_activity
        
        return sequence
    
    def get_transition_probabilities(self, activity: str) -> Dict:
        """
        Get all transition probabilities from an activity.
        
        Args:
            activity: Activity name
            
        Returns:
            Dictionary of transition probabilities
        """
        if activity not in self.transition_matrix:
            return {}
        
        transitions = self.transition_matrix[activity]
        total = sum(transitions.values())
        
        return {
            next_act: round(count / total, 4)
            for next_act, count in sorted(transitions.items(), key=lambda x: -x[1])
        }
