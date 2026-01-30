"""
LTL Verification Module for Process Mining Dashboard.
Implements Linear Temporal Logic property verification on event logs.
"""
import pm4py
from typing import List, Dict, Tuple
import re


def get_activity_name(event):
    """Safely extract activity name from a pm4py event."""
    if hasattr(event, 'get'):
        return event.get('concept:name', str(event))
    elif isinstance(event, dict):
        return event.get('concept:name', str(event))
    else:
        return str(event)

class LTLVerifier:
    """
    LTL (Linear Temporal Logic) Verifier for checking process properties.
    
    Supports common LTL patterns:
    - Eventually (F/◇): Something will happen at some point
    - Always (G/□): Something is always true
    - Next (X/○): Something is true in the next state
    - Until (U): Something holds until another thing becomes true
    - Response: If A then eventually B
    - Precedence: B only if preceded by A
    """
    
    PREDEFINED_PROPERTIES = {
        'eventually_complete': {
            'name': 'Eventually Complete',
            'description': 'Every trace eventually reaches a completion activity',
            'formula': 'F(end)',
            'type': 'safety'
        },
        'no_deadlock': {
            'name': 'No Deadlock',
            'description': 'The process never gets stuck in a non-final state',
            'formula': 'G(active -> F(end))',
            'type': 'liveness'
        },
        'activity_ordering': {
            'name': 'Activity Ordering',
            'description': 'Certain activities must occur in a specific order',
            'formula': 'G(A -> X(F(B)))',
            'type': 'ordering'
        }
    }
    
    def __init__(self, log=None):
        """
        Initialize LTL Verifier.
        
        Args:
            log: PM4Py event log
        """
        self.log = log
        self.activities = set()
        if log:
            self._extract_activities()
    
    def set_log(self, log):
        """Set the event log to verify."""
        self.log = log
        self._extract_activities()
    
    def _extract_activities(self):
        """Extract unique activities from the log."""
        if self.log is not None:
            df = pm4py.convert_to_dataframe(self.log)
            if 'concept:name' in df.columns:
                self.activities = set(df['concept:name'].unique())
    
    def verify_response_pattern(self, activity_a: str, activity_b: str) -> Dict:
        """
        Verify Response Pattern: If A occurs, then B eventually follows.
        LTL Formula: G(A → F(B))
        
        Args:
            activity_a: Trigger activity
            activity_b: Response activity
            
        Returns:
            Verification result dictionary
        """
        if self.log is None:
            return {'error': 'No event log loaded'}
        
        violations = []
        total_traces = 0
        satisfying_traces = 0
        
        for trace in self.log:
            total_traces += 1
            trace_activities = [get_activity_name(event) for event in trace]
            
            # Check if A implies eventually B
            a_indices = [i for i, act in enumerate(trace_activities) if act == activity_a]
            
            if not a_indices:
                # A never occurs, property trivially satisfied
                satisfying_traces += 1
                continue
            
            # Check if B occurs after each occurrence of A
            trace_valid = True
            for a_idx in a_indices:
                b_after = any(act == activity_b for act in trace_activities[a_idx:])
                if not b_after:
                    trace_valid = False
                    violations.append({
                        'trace_id': trace.attributes.get('concept:name', str(total_traces)),
                        'position': a_idx,
                        'message': f"'{activity_a}' at position {a_idx} is not followed by '{activity_b}'"
                    })
                    break
            
            if trace_valid:
                satisfying_traces += 1
        
        return {
            'property': 'Response Pattern',
            'formula': f'G({activity_a} → F({activity_b}))',
            'description': f"Whenever '{activity_a}' occurs, '{activity_b}' must eventually follow",
            'total_traces': total_traces,
            'satisfying_traces': satisfying_traces,
            'satisfaction_rate': round(satisfying_traces / total_traces * 100, 2) if total_traces > 0 else 0,
            'violations': violations[:10],  # Limit to first 10 violations
            'satisfied': len(violations) == 0
        }
    
    def verify_precedence_pattern(self, activity_a: str, activity_b: str) -> Dict:
        """
        Verify Precedence Pattern: B can only occur if A has occurred before.
        LTL Formula: (¬B U A) ∨ G(¬B)
        
        Args:
            activity_a: Preceding activity
            activity_b: Dependent activity
            
        Returns:
            Verification result dictionary
        """
        if self.log is None:
            return {'error': 'No event log loaded'}
        
        violations = []
        total_traces = 0
        satisfying_traces = 0
        
        for trace in self.log:
            total_traces += 1
            trace_activities = [get_activity_name(event) for event in trace]
            
            trace_valid = True
            a_seen = False
            
            for i, activity in enumerate(trace_activities):
                if activity == activity_a:
                    a_seen = True
                elif activity == activity_b and not a_seen:
                    trace_valid = False
                    violations.append({
                        'trace_id': trace.attributes.get('concept:name', str(total_traces)),
                        'position': i,
                        'message': f"'{activity_b}' at position {i} occurs before '{activity_a}'"
                    })
                    break
            
            if trace_valid:
                satisfying_traces += 1
        
        return {
            'property': 'Precedence Pattern',
            'formula': f'(¬{activity_b} U {activity_a}) ∨ G(¬{activity_b})',
            'description': f"'{activity_b}' can only occur if '{activity_a}' has occurred before",
            'total_traces': total_traces,
            'satisfying_traces': satisfying_traces,
            'satisfaction_rate': round(satisfying_traces / total_traces * 100, 2) if total_traces > 0 else 0,
            'violations': violations[:10],
            'satisfied': len(violations) == 0
        }
    
    def verify_existence_pattern(self, activity: str, min_occurrences: int = 1) -> Dict:
        """
        Verify Existence Pattern: An activity occurs at least N times in each trace.
        LTL Formula: F(activity) for min_occurrences = 1
        
        Args:
            activity: Activity to check
            min_occurrences: Minimum required occurrences
            
        Returns:
            Verification result dictionary
        """
        if self.log is None:
            return {'error': 'No event log loaded'}
        
        violations = []
        total_traces = 0
        satisfying_traces = 0
        
        for trace in self.log:
            total_traces += 1
            trace_activities = [get_activity_name(event) for event in trace]
            count = trace_activities.count(activity)
            
            if count >= min_occurrences:
                satisfying_traces += 1
            else:
                violations.append({
                    'trace_id': trace.attributes.get('concept:name', str(total_traces)),
                    'message': f"'{activity}' occurs {count} times, expected at least {min_occurrences}"
                })
        
        return {
            'property': 'Existence Pattern',
            'formula': f'F({activity})' if min_occurrences == 1 else f'F({activity}) with count ≥ {min_occurrences}',
            'description': f"'{activity}' must occur at least {min_occurrences} time(s) in each trace",
            'total_traces': total_traces,
            'satisfying_traces': satisfying_traces,
            'satisfaction_rate': round(satisfying_traces / total_traces * 100, 2) if total_traces > 0 else 0,
            'violations': violations[:10],
            'satisfied': len(violations) == 0
        }
    
    def verify_absence_pattern(self, activity: str) -> Dict:
        """
        Verify Absence Pattern: An activity never occurs.
        LTL Formula: G(¬activity)
        
        Args:
            activity: Activity that should not occur
            
        Returns:
            Verification result dictionary
        """
        if self.log is None:
            return {'error': 'No event log loaded'}
        
        violations = []
        total_traces = 0
        satisfying_traces = 0
        
        for trace in self.log:
            total_traces += 1
            trace_activities = [get_activity_name(event) for event in trace]
            
            if activity in trace_activities:
                idx = trace_activities.index(activity)
                violations.append({
                    'trace_id': trace.attributes.get('concept:name', str(total_traces)),
                    'position': idx,
                    'message': f"Forbidden activity '{activity}' found at position {idx}"
                })
            else:
                satisfying_traces += 1
        
        return {
            'property': 'Absence Pattern',
            'formula': f'G(¬{activity})',
            'description': f"'{activity}' should never occur in any trace",
            'total_traces': total_traces,
            'satisfying_traces': satisfying_traces,
            'satisfaction_rate': round(satisfying_traces / total_traces * 100, 2) if total_traces > 0 else 0,
            'violations': violations[:10],
            'satisfied': len(violations) == 0
        }
    
    def get_available_activities(self) -> List[str]:
        """Get list of available activities in the log."""
        return sorted(list(self.activities))
    
    def get_trace_statistics(self) -> Dict:
        """Get statistics about traces in the log."""
        if self.log is None:
            return {}
        
        trace_lengths = [len(trace) for trace in self.log]
        
        return {
            'total_traces': len(self.log),
            'min_length': min(trace_lengths) if trace_lengths else 0,
            'max_length': max(trace_lengths) if trace_lengths else 0,
            'avg_length': round(sum(trace_lengths) / len(trace_lengths), 2) if trace_lengths else 0,
            'unique_activities': len(self.activities)
        }
