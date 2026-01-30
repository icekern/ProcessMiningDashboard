"""
AI Analysis Module for Process Mining Dashboard.
Unifies statistical anomalies and LLM-based insights into a consistent API.
"""
import numpy as np
import pandas as pd
from collections import Counter
import pm4py
from typing import Dict, List, Any

class AIAnalyst:
    """
    Intelligent Process Analyst that combines hard statistics with 
    pattern recognition to generate actionable insights.
    """
    
    def __init__(self, process_engine):
        self.engine = process_engine
        self.log = None
        self.df = None
    
    def set_data(self, log):
        self.raw_log = log
        self.df = pm4py.convert_to_dataframe(log)
        
        # Sampling Logic
        n_cases = self.df['case:concept:name'].nunique()
        self.total_cases = n_cases
        self.is_sampled = False
        
        SAMPLE_LIMIT = 1000
        if n_cases > SAMPLE_LIMIT:
            try:
                # Randomly sample case IDs
                all_cases = self.df['case:concept:name'].unique()
                sampled_cases = np.random.choice(all_cases, SAMPLE_LIMIT, replace=False)
                
                # Filter DataFrame
                self.df = self.df[self.df['case:concept:name'].isin(sampled_cases)]
                
                # Convert back to log for pm4py variant analysis
                # Note: conversion might be slow, but safer than running variants on 100k cases
                self.log = pm4py.convert_to_event_log(self.df)
                self.is_sampled = True
            except Exception as e:
                print(f"Sampling failed, using full log: {e}")
                self.log = log
        else:
            self.log = log
        
    def get_process_health_score(self) -> Dict[str, Any]:
        """
        Calculate a comprehensive 'Health Score' (0-100) for the process.
        Based on: conformance (if avail), variance, performance, and noise.
        """
        if self.log is None:
            return {'score': 0, 'grade': 'N/A', 'factors': {}}
            
        score = 100
        penalties = []
        
        # 1. Variance Penalty (Too many unique variants = chaotic process)
        # 1. Variance Penalty
        try:
            variants = pm4py.get_variants_as_tuples(self.log)
            num_cases = len(self.log)
            num_variants = len(variants)
            variation_ratio = num_variants / num_cases if num_cases > 0 else 1
            
            if variation_ratio > 0.5:
                penalty = 20
                score -= penalty
                penalties.append({'factor': 'High Variation', 'penalty': penalty, 'desc': f'{len(variants)} variants in {num_cases} cases'})
            elif variation_ratio > 0.2:
                penalty = 10
                score -= penalty
                penalties.append({'factor': 'Moderate Variation', 'penalty': penalty, 'desc': 'Significant number of process paths'})
        except Exception as e:
            print(f"Variance check failed: {e}")
            variation_ratio = 0 # Assume best case on error

        # 2. Performance Penalty (Long running cases)
        # We need case duration
        self.df['case:concept:name'] = self.df['case:concept:name'].astype(str)
        case_durations = self.df.groupby('case:concept:name')['time:timestamp'].agg(lambda x: x.max() - x.min())
        # Convert to hours
        durations_hours = case_durations.dt.total_seconds() / 3600
        
        # Simple heuristic: if std deviation is huge compared to mean, process is unstable
        mean_dur = float(durations_hours.mean()) if len(durations_hours) > 0 else 0.0
        std_dur = float(durations_hours.std()) if len(durations_hours) > 0 else 0.0
        
        if std_dur > mean_dur and mean_dur > 0:
            penalty = 15
            score -= penalty
            penalties.append({'factor': 'Unstable Duration', 'penalty': penalty, 'desc': 'High volatility in processing times'})
            
        # 3. Rework Penalty (Self-loops or repeated activities)
        # Count total events vs total events if unique per case
        total_events = len(self.df)
        unique_events_per_case = self.df.groupby(['case:concept:name', 'concept:name']).size().reset_index(name='count')
        # If count > 1, it means rework
        rework_count = (unique_events_per_case['count'] > 1).sum()
        rework_ratio = rework_count / total_events if total_events > 0 else 0
        
        if rework_ratio > 0.1:
             penalty = 15
             score -= penalty
             penalties.append({'factor': 'High Rework', 'penalty': penalty, 'desc': 'Frequent repetition of activities'})

        # 4. Conformance (if model exists in engine)
        if self.engine.current_model and 'fitness' in self.engine.metrics:
            fitness = self.engine.metrics['fitness']
            if fitness and fitness < 0.8:
                penalty = int((0.8 - fitness) * 50) # Heavy penalty for low fitness
                score -= penalty
                penalties.append({'factor': 'Poor Conformance', 'penalty': penalty, 'desc': f'Low fitness ({fitness:.2f})'})

        score = max(0, int(score))
        
        # Grade 
        if score >= 90: grade = 'A'
        elif score >= 80: grade = 'B'
        elif score >= 70: grade = 'C'
        elif score >= 50: grade = 'D'
        else: grade = 'F'
        
        return {
            'score': score,
            'grade': grade,
            'details': penalties,
            'metrics': {
                'variation_ratio': round(variation_ratio, 2),
                'avg_duration_hours': round(mean_dur, 1),
                'rework_ratio': round(rework_ratio, 2)
            }
        }

    def generate_insights(self) -> List[Dict[str, Any]]:
        """
        Generate structured insight cards.
        """
        insights = []
        
        if self.log is None:
            return []
            
        # --- Insight 1: Bottlenecks (Activity Duration) ---
        # Calculate time between events
        # This is expensive in pandas for huge logs, approximations used
        # We look at average time *spent* in an activity (impossible without start/complete lifecycle)
        # OR average time *until next activity*
        try:
            self.df.sort_values(['case:concept:name', 'time:timestamp'], inplace=True)
            self.df['next_time'] = self.df.groupby('case:concept:name')['time:timestamp'].shift(-1)
            self.df['duration'] = (self.df['next_time'] - self.df['time:timestamp']).dt.total_seconds()
            
            avg_duration_by_act = self.df.groupby('concept:name')['duration'].mean().sort_values(ascending=False)
            
            top_bottleneck = avg_duration_by_act.index[0]
            avg_sec = avg_duration_by_act.iloc[0]
            if not np.isnan(avg_sec):
                avg_hours = avg_sec / 3600
                insights.append({
                    'title': 'Major Bottleneck Detected',
                    'type': 'performance',
                    'severity': 'high' if avg_hours > 24 else 'medium',
                    'icon': '⏱️',
                    'content': f"The activity **'{top_bottleneck}'** is slowing down the process, taking an average of **{avg_hours:.1f} hours** to complete transition.",
                    'recommendation': 'Investigate resource allocation for this specific step.'
                })
        except Exception:
            pass # Skip if calc fails

        # --- Insight 2: Rare Paths (Anomalies) ---
        # --- Insight 2: Rare Paths (Anomalies) ---
        try:
            variants = pm4py.get_variants_as_tuples(self.log)
            if len(variants) > 0:
                # Helper to safely get count
                def get_variant_count(val):
                    if isinstance(val, int): return val
                    if hasattr(val, '__len__'): return len(val)
                    return 1

                sorted_variants = sorted(variants.items(), key=lambda x: get_variant_count(x[1]))
                rare_variants = [v for v in sorted_variants if get_variant_count(v[1]) == 1]
            else:
                sorted_variants = []
                rare_variants = []
        except Exception as e:
            print(f"Variant analysis failed: {e}")
            variants = {}
            sorted_variants = []
            rare_variants = []
        
        if len(rare_variants) > 0:
            insights.append({
                'title': 'Process Deviations',
                'type': 'compliance',
                'severity': 'medium',
                'icon': '🔀',
                'content': f"Detected **{len(rare_variants)} unique process paths** that occur only once. These outlier cases often represent compliance risks.",
                'recommendation': 'Audit these specific cases for standard operating procedure compliance.'
            })

        # --- Insight 3: Rework/Loops ---
        # (re-using logic from health score but descriptive)
        # Find likely self-loops
        self_loops = []
        for case, group in self.df.groupby('case:concept:name'):
            acts = group['concept:name'].tolist()
            for i in range(len(acts)-1):
                if acts[i] == acts[i+1]:
                    self_loops.append(acts[i])
        
        if self_loops:
            most_common_loop = Counter(self_loops).most_common(1)[0]
            insights.append({
                'title': 'Inefficient Rework',
                'type': 'quality',
                'severity': 'low',
                'icon': '🔄',
                'content': f"Activity **'{most_common_loop[0]}'** is frequently repeated immediately (identified **{most_common_loop[1]}** times).",
                'recommendation': 'Check if "First Time Right" principles are being followed.'
            })

        # --- Insight 4: Workload ---
        # Time-based distribution
        self.df['hour'] = self.df['time:timestamp'].dt.hour
        busy_hour = self.df['hour'].mode()[0]
        
        insights.append({
            'title': 'Peak Load Analysis',
            'type': 'resource',
            'severity': 'info',
            'icon': '📊',
            'content': f"The process experiences peak transaction volume around **{busy_hour}:00**. Resource utilization is highest during this window.",
            'recommendation': 'Ensure sufficient staffing during peak hours.'
        })

        return insights

    def generate_narrative(self, health_data: Dict[str, Any], insights: List[Dict[str, Any]]) -> str:
        """
        Generate a natural language summary of the process health.
        Simulates an LLM response using template-based logic.
        """
        score = health_data.get('score', 0)
        grade = health_data.get('grade', 'F')
        metrics = health_data.get('metrics', {})
        
        # Intro
        narrative = f"Based on the analysis, your process is currently rated at a **Grade {grade} ({score}/100)**. "
        
        if self.is_sampled:
            narrative = f"(Note: Analysis based on a random sample of 1000 cases from {self.total_cases} total). " + narrative
        
        if score >= 80:
            narrative += "The process flow is efficient and compliant, with minimal deviations. "
        elif score >= 60:
            narrative += "The process is functional but shows distinct signs of inefficiency that require attention. "
        else:
            narrative += "Critical structural issues are detected, leading to significant delays and compliance risks. "
            
        # Variation
        var_ratio = metrics.get('variation_ratio', 0)
        if var_ratio > 0.5:
            narrative += "A primary concern is the **high process variation**, meaning there is little standardization in how cases are handled. "
        elif var_ratio < 0.1:
            narrative += "Standardization is high, which is excellent for predictability. "
            
        # Rework
        rework = metrics.get('rework_ratio', 0)
        if rework > 0.15:
            narrative += f"Additionally, there is a **high rate of rework ({int(rework*100)}%)**, suggesting activities are frequently repeated. "
            
        # Insights Integration
        bottlenecks = [i for i in insights if i['type'] == 'performance']
        if bottlenecks:
            b = bottlenecks[0]
            narrative += f"\n\n**Key Attention Point:** {b['content']} "
            
        compliances = [i for i in insights if i['type'] == 'compliance']
        if compliances:
             narrative += f"Furthermore, {compliances[0]['content']}"

        return narrative

    def predict_future(self, current_trace_str: List[str]) -> Dict[str, Any]:
        """
        Simulate future path for a partial trace.
        """
        # Simple Markov logic (can use ActivityPredictor logic)
        return {} # Placeholder, use existing module logic via API

    def _format_bottlenecks_for_llm(self) -> str:
        """Helper to format engine bottlenecks string."""
        try:
            bottlenecks = self.engine.get_petri_bottlenecks()
            if not bottlenecks:
                return "No specific bottlenecks detected in Petri Net transitions."
            
            lines = []
            for i, b in enumerate(bottlenecks):
                lines.append(f"{i+1}. Activity '{b['activity']}': Avg Wait {b['avg_waiting_hours']}h (Max {b['max_waiting_hours']}h) - Occurred {b['frequency']} times")
            return "\n".join(lines)
        except Exception as e:
            return f"Error retrieving detailed bottlenecks: {str(e)}"

    def generate_llm_report(self) -> str:
        """Generate a complete text report formatted for an LLM to analyze."""
        if self.log is None: return "No data loaded."
        
        health = self.get_process_health_score()
        insights = self.generate_insights()
        model = self.engine.get_model_statistics()
        data_summary = self.engine.get_data_summary()
        
        report = f"""PROCESS MINING COMPREHENSIVE REPORT
====================================
1. DATASET OVERVIEW
- Events: {data_summary.get('total_events')}
- Cases: {data_summary.get('unique_cases')}
- Activities: {data_summary.get('unique_activities')}

2. PROCESS HEALTH & PERFORMANCE
- Score: {health['score']}/100 (Grade {health['grade']})
- Avg Cycle Time: {health['metrics']['avg_duration_hours']} hours
- Process Complexity (Variation Ratio): {health['metrics']['variation_ratio']}
- Rework Intensity: {health['metrics']['rework_ratio']}

3. FORMAL MODEL (PETRI NET)
- Nodes: {model.get('num_places', 0)} places, {model.get('num_transitions', 0)} transitions
- Fitness: {model.get('fitness', 'N/A')}
- Precision: {model.get('precision', 'N/A')}

4. DETAILED BOTTLENECK ANALYSIS (waiting times between formal transitions)
{self._format_bottlenecks_for_llm()}
- Connectivity: {model.get('num_arcs', 0)} arcs
- Conformance (Fitness): {model.get('fitness', 'N/A')}

4. STATISTICAL INSIGHTS
"""
        for i, ins in enumerate(insights):
            report += f"- {ins['title']} ({ins['type']}): {ins['content']}\n"
            
        return report
