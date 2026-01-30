"""
Process Mining Module for Process Mining Dashboard.
Implements process discovery algorithms and conformance checking.
Uses modern PM4Py simplified API.
"""
import pm4py
import pandas as pd
import os
from datetime import datetime


class ProcessMiningEngine:
    """
    Process Mining Engine implementing multiple discovery algorithms
    and conformance checking metrics.
    """
    
    def __init__(self, output_folder: str = "static/images/generated"):
        """
        Initialize the Process Mining Engine.
        
        Args:
            output_folder: Folder to save generated visualizations
        """
        self.output_folder = output_folder
        os.makedirs(output_folder, exist_ok=True)
        self.log = None
        self.current_model = None
        self.metrics = {}
        self.last_algorithm = None
        self.last_discovery_time = None
    
    def load_csv(self, filepath: str, case_col: str = None, activity_col: str = None, 
                 timestamp_col: str = None) -> dict:
        """
        Load and parse a CSV file into an event log.
        """
        try:
            # First, try to read with standard pandas inference (header='infer')
            # and common separators
            df = None
            parsing_method = "standard"
            
            for delimiter in [',', ';', '\t', '|']:
                try:
                    # Read first few lines to check structure
                    preview = pd.read_csv(filepath, nrows=5, sep=delimiter, encoding='utf-8-sig')
                    if preview.shape[1] > 1:
                        df = pd.read_csv(filepath, sep=delimiter, encoding='utf-8-sig')
                        break
                except:
                    continue
            
            # If standard parsing failed or produced weird results, try the MIT format fallback
            # (space separated, no header, split date/time)
            if df is None or len(df.columns) < 2:
                try:
                    df = pd.read_csv(filepath, header=None, sep=r'\s+', engine='python')
                    parsing_method = "mit_fallback"
                except:
                    pass
            
            if df is None:
                raise Exception("Could not parse CSV file. Please check delimiters.")

            # --- Column Mapping Logic ---
            
            # Normalize column names for easier matching (if headers exist)
            if parsing_method == "standard":
                df.columns = [str(c).strip() for c in df.columns]
                lower_cols = {c.lower(): c for c in df.columns}
                
                # Try to find standard columns if not provided
                if not case_col:
                    for candidate in ['case:concept:name', 'case', 'case_id', 'caseid', 'id', 'trace_id', 'trace']:
                        if candidate in lower_cols:
                            case_col = lower_cols[candidate]
                            break
                            
                if not activity_col:
                    for candidate in ['activity', 'event', 'task', 'operation', 'concept:name', 'label']:
                        if candidate in lower_cols:
                            activity_col = lower_cols[candidate]
                            break
                            
                if not timestamp_col:
                    for candidate in ['timestamp', 'time', 'date', 'start_time', 'end_time', 'time:timestamp', 'complete']:
                        if candidate in lower_cols:
                            timestamp_col = lower_cols[candidate]
                            break
            
            # --- Specific Handling for MIT Dataset Format (No Header) ---
            if parsing_method == "mit_fallback" or (parsing_method == "standard" and '0' in df.columns):
                 # MIT format often has: Date, Time, Activity, ...
                 # Or pure numeric indices if header=None
                 
                 # Check if we need to merge date and time (common in legacy logs)
                 if df.shape[1] >= 2:
                     first_val = str(df.iloc[0, 0])
                     second_val = str(df.iloc[0, 1])
                     
                     # Simple heuristic: if col 0 is date-like and col 1 is time-like
                     is_date = '20' in first_val or '-' in first_val or '/' in first_val
                     is_time = ':' in second_val
                     
                     if is_date and is_time:
                         try:
                             df['timestamp_combined'] = df.iloc[:, 0].astype(str) + ' ' + df.iloc[:, 1].astype(str)
                             timestamp_col = 'timestamp_combined'
                             # Heuristic for other columns in this specific format
                             if df.shape[1] >= 3: activity_col = df.columns[2]
                             # If MIT format, usually no case ID, so we might need to generate one
                         except:
                             pass

            # --- Final Column Assignment ---
            
            # If still missing columns, fallback to positional
            if not timestamp_col and df.shape[1] >= 1: timestamp_col = df.columns[0]
            if not activity_col and df.shape[1] >= 2: activity_col = df.columns[1]
            if not case_col and df.shape[1] >= 3: case_col = df.columns[2] # Often case is 3rd or we generate it

            # --- Standardization ---

            # Standardize Timestamp
            if timestamp_col in df.columns:
                df['time:timestamp'] = pd.to_datetime(df[timestamp_col], errors='coerce', utc=True)
                # Drop rows with invalid timestamps
                df = df.dropna(subset=['time:timestamp'])
            else:
                 # Last resort: use current time or index (not ideal but avoids crash)
                 df['time:timestamp'] = pd.Timestamp.now()

            # Standardize Activity
            if activity_col and activity_col in df.columns:
                df['concept:name'] = df[activity_col].astype(str)
            else:
                df['concept:name'] = "Unknown Activity"

            # Standardize Case ID
            if case_col and case_col in df.columns:
                df['case:concept:name'] = df[case_col].astype(str)
            else:
                # If no case ID, treat each row as a case or group by day? 
                # Better default: Treat as single case if small, or generate per-day if large timespan?
                # For safety, let's group by date as a simple heuristic for unknown logs, 
                # or just use row index if we really have no clue.
                if 'time:timestamp' in df.columns:
                    df['case:concept:name'] = df['time:timestamp'].dt.date.astype(str)
                else:
                    df['case:concept:name'] = df.index.astype(str)

            # Convert to event log using pm4py
            # Ensure we only keep necessary columns to avoid clutter
            final_df = df[['case:concept:name', 'concept:name', 'time:timestamp']].copy()
            # Preserve other columns as attributes if needed? For now keep it simple.
            
            self.log = pm4py.convert_to_event_log(final_df)
            
            # Generate summary
            summary = {
                'total_events': len(final_df),
                'unique_activities': final_df['concept:name'].nunique(),
                'unique_cases': final_df['case:concept:name'].nunique(),
                'time_range': f"{final_df['time:timestamp'].min()} to {final_df['time:timestamp'].max()}",
                'top_activities': final_df['concept:name'].value_counts().head(200).to_dict(),
                'activities_list': sorted(final_df['concept:name'].unique().tolist())
            }
            return summary
        except Exception as e:
            import traceback
            traceback.print_exc()
            raise Exception(f"Error loading CSV: {str(e)}")
    
    def load_xes(self, filepath: str) -> dict:
        """Load an XES file into an event log."""
        try:
            self.log = pm4py.read_xes(filepath)
            df = pm4py.convert_to_dataframe(self.log)
            summary = {
                'total_events': len(df),
                'unique_activities': df['concept:name'].nunique() if 'concept:name' in df.columns else 0,
                'unique_cases': df['case:concept:name'].nunique() if 'case:concept:name' in df.columns else 0,
                'time_range': f"{df['time:timestamp'].min()} to {df['time:timestamp'].max()}" if 'time:timestamp' in df.columns else 'N/A',
                'top_activities': df['concept:name'].value_counts().head(200).to_dict() if 'concept:name' in df.columns else {},
                'activities_list': sorted(df['concept:name'].unique().tolist()) if 'concept:name' in df.columns else []
            }
            return summary
        except Exception as e:
            raise Exception(f"Error loading XES: {str(e)}")
    
    def run_alpha_miner(self) -> dict:
        """Execute Alpha Miner algorithm."""
        if self.log is None:
            raise Exception("No event log loaded")
        
        try:
            # Use simplified PM4Py API
            net, initial_marking, final_marking = pm4py.discover_petri_net_alpha(self.log)
            self.current_model = (net, initial_marking, final_marking)
            
            # Calculate metrics
            metrics = self._calculate_metrics(net, initial_marking, final_marking)
            
            # Save visualization (handle Graphviz errors)
            img_path = os.path.join(self.output_folder, "alpha_miner.png")
            try:
                pm4py.save_vis_petri_net(net, initial_marking, final_marking, img_path)
            except Exception as viz_error:
                print(f"Visualization warning: {viz_error}")
                img_path = None
            
            self.last_algorithm = 'Alpha Miner'
            self.last_discovery_time = datetime.now()
            return {
                'algorithm': 'Alpha Miner',
                'metrics': metrics,
                'visualization': img_path
            }
        except Exception as e:
            raise Exception(f"Alpha Miner error: {str(e)}")
    
    def run_heuristics_miner(self, threshold: float = 0.5) -> dict:
        """Execute Heuristics Miner algorithm."""
        if self.log is None:
            raise Exception("No event log loaded")
        
        try:
            # Use simplified PM4Py API
            heu_net = pm4py.discover_heuristics_net(self.log, dependency_threshold=threshold)
            
            # Convert to Petri net for metrics and visualization
            net, initial_marking, final_marking = pm4py.convert_to_petri_net(heu_net)
            self.current_model = (net, initial_marking, final_marking)
            
            # Calculate metrics
            metrics = self._calculate_metrics(net, initial_marking, final_marking)
            
            # Save Petri Net visualization (consistent with other miners)
            img_path = os.path.join(self.output_folder, "heuristics_miner.png")
            try:
                pm4py.save_vis_petri_net(net, initial_marking, final_marking, img_path)
            except Exception as viz_error:
                print(f"Visualization warning: {viz_error}")
                img_path = None
            
            self.last_algorithm = 'Heuristics Miner'
            self.last_discovery_time = datetime.now()
            return {
                'algorithm': 'Heuristics Miner',
                'threshold': threshold,
                'metrics': metrics,
                'visualization': img_path
            }
        except Exception as e:
            raise Exception(f"Heuristics Miner error: {str(e)}")
    
    def run_inductive_miner(self, noise_threshold: float = 0.0) -> dict:
        """Execute Inductive Miner algorithm."""
        if self.log is None:
            raise Exception("No event log loaded")
        
        try:
            # Use simplified PM4Py API
            net, initial_marking, final_marking = pm4py.discover_petri_net_inductive(
                self.log, 
                noise_threshold=noise_threshold
            )
            self.current_model = (net, initial_marking, final_marking)
            
            # Calculate metrics
            metrics = self._calculate_metrics(net, initial_marking, final_marking)
            
            # Save visualization
            img_path = os.path.join(self.output_folder, "inductive_miner.png")
            try:
                pm4py.save_vis_petri_net(net, initial_marking, final_marking, img_path)
            except Exception as viz_error:
                print(f"Visualization warning: {viz_error}")
                img_path = None
            
            self.last_algorithm = 'Inductive Miner'
            self.last_discovery_time = datetime.now()
            return {
                'algorithm': 'Inductive Miner',
                'noise_threshold': noise_threshold,
                'metrics': metrics,
                'visualization': img_path
            }
        except Exception as e:
            raise Exception(f"Inductive Miner error: {str(e)}")
    
    def _calculate_metrics(self, net, initial_marking, final_marking) -> dict:
        """Calculate conformance checking metrics."""
        metrics = {}
        
        if self.log is None:
            print("Warning: Cannot calculate metrics, log is None")
            return {}

        # Ensure correct types for pm4py
        # pm4py 2.x+ usually handles different log variants, but explicit is better
        
        try:
            # Fitness (Token-Based Replay)
            # Check if we have the necessary components
            if net and initial_marking and final_marking:
                fitness = pm4py.fitness_token_based_replay(self.log, net, initial_marking, final_marking)
                metrics['fitness'] = round(fitness.get('average_trace_fitness', fitness.get('log_fitness', 0)), 4)
            else:
                metrics['fitness'] = None
        except Exception as e:
            print(f"Error calculating fitness: {e}")
            metrics['fitness'] = None
        
        try:
            # Precision (Token-Based Replay)
            if net and initial_marking and final_marking:
                precision = pm4py.precision_token_based_replay(self.log, net, initial_marking, final_marking)
                metrics['precision'] = round(precision, 4)
            else:
                 metrics['precision'] = None
        except Exception as e:
            print(f"Error calculating precision: {e}")
            metrics['precision'] = None
        
        try:
            # Generalization
            if net and initial_marking and final_marking:
                generalization = pm4py.generalization_tbr(self.log, net, initial_marking, final_marking)
                metrics['generalization'] = round(generalization, 4)
            else:
                 metrics['generalization'] = None
        except Exception as e:
             # Generalization often fails on disconnected nets or specific structures
            print(f"Error calculating generalization: {e}")
            metrics['generalization'] = None
        
        try:
            # Simplicity
            if net:
                # Try pm4py first
                try:
                    simplicity = pm4py.simplicity_petri_net(net)
                except:
                    simplicity = None
                
                # Fallback: Structural Simplicity (Inverse of Avg Degree)
                if simplicity is None or simplicity == 0:
                    num_places = len(net.places)
                    num_transitions = len(net.transitions)
                    num_arcs = len(net.arcs)
                    num_nodes = num_places + num_transitions
                    
                    if num_nodes > 0:
                        # Simple heuristic: ideal is 1 in/out per node (avg degree 2). 
                        # Higher degree = complex.
                        avg_degree = (2 * num_arcs) / num_nodes
                        # Squash to 0-1 range. 
                        # If avg_degree <= 2 (linear), score 1.
                        # If avg_degree >> 2, score drops.
                        simplicity = 1.0 / (1.0 + max(0, avg_degree - 2.0))
                    else:
                        simplicity = 0.0
                        
                metrics['simplicity'] = round(simplicity, 4)
            else:
                 metrics['simplicity'] = None
        except Exception as e:
            print(f"Error calculating simplicity: {e}")
            metrics['simplicity'] = None
        
        self.metrics = metrics
        return metrics
    
    def get_data_summary(self) -> dict:
        """Get summary of the loaded data."""
        if self.log is None:
            return {}
        
        df = pm4py.convert_to_dataframe(self.log)
        return {
            'total_events': len(df),
            'unique_activities': df['concept:name'].nunique() if 'concept:name' in df.columns else 0,
            'unique_cases': df['case:concept:name'].nunique() if 'case:concept:name' in df.columns else 0,
            'top_activities': df['concept:name'].value_counts().head(200).to_dict() if 'concept:name' in df.columns else {},
            'activities_list': sorted(df['concept:name'].unique().tolist()) if 'concept:name' in df.columns else []
        }

    def calculate_conformance_metrics(self) -> dict:
        """Calculate conformance metrics on the current model and log."""
        if self.log is None:
            raise Exception("No event log loaded")
        if self.current_model is None:
            raise Exception("No process model discovered yet. Run discovery first.")
            
        net, initial_marking, final_marking = self.current_model
        return self._calculate_metrics(net, initial_marking, final_marking)

    def get_extended_statistics(self) -> dict:
        """
        Calculate extended statistics for dashboard visualization:
        - Top Variants
        - Activity Distribution
        - Repeated Activities (Self-loops)
        """
        if self.log is None:
            raise Exception("No data loaded")

        stats = {}

        # 1. Variants
        variants = pm4py.get_variants_as_tuples(self.log)
        
        # Helper to get count regardless of type (list of traces vs int count)
        def get_count(val):
            return val if isinstance(val, int) else len(val)

        # Sort by number of traces
        sorted_variants = sorted(variants.items(), key=lambda x: get_count(x[1]), reverse=True)[:10]
        stats['top_variants'] = [
            {'variant': " -> ".join(v), 'count': get_count(c)} 
            for v, c in sorted_variants
        ]

        # 2. Activity Distribution (Top 15)
        df = pm4py.convert_to_dataframe(self.log)
        if 'concept:name' in df.columns:
            counts = df['concept:name'].value_counts().head(15)
            stats['activities'] = [{'name': k, 'count': int(v)} for k, v in counts.items()]
        
        # 3. Repeated Activities (Self-loops > 2)
        repetition_stats = {} # 'Activity': max_streak
        
        for variant_tuple, traces_or_count in variants.items():
            count = get_count(traces_or_count)
            if not variant_tuple: continue
            
            # check tuple for consecutive duplicates
            current_act = variant_tuple[0]
            current_streak = 1
            
            for i in range(1, len(variant_tuple)):
                act = variant_tuple[i]
                if act == current_act:
                    current_streak += 1
                else:
                    if current_streak >= 3:
                        # Record streak
                        if current_act not in repetition_stats: repetition_stats[current_act] = {}
                        if current_streak not in repetition_stats[current_act]: repetition_stats[current_act][current_streak] = 0
                        repetition_stats[current_act][current_streak] += count
                    
                    current_act = act
                    current_streak = 1
            
            # Check last
            if current_streak >= 3:
                if current_act not in repetition_stats: repetition_stats[current_act] = {}
                if current_streak not in repetition_stats[current_act]: repetition_stats[current_act][current_streak] = 0
                repetition_stats[current_act][current_streak] += count

        # Flatten for chart: "Activity X (N times)" -> Count
        flattened_repetitions = []
        for act, data in repetition_stats.items():
            for streak, count in data.items():
                flattened_repetitions.append({
                    'label': f"{act} ({streak}x)",
                    'activity': act,
                    'repetitions': streak,
                    'count': count
                })
        
        # Sort by count
        stats['repeated_activities'] = sorted(flattened_repetitions, key=lambda x: x['count'], reverse=True)[:15]

        # 4. Start/End Activities
        start_activities = pm4py.get_start_activities(self.log)
        end_activities = pm4py.get_end_activities(self.log)
        
        stats['start_activities'] = [{'name': k, 'count': v} for k, v in sorted(start_activities.items(), key=lambda x: x[1], reverse=True)[:5]]
        stats['end_activities'] = [{'name': k, 'count': v} for k, v in sorted(end_activities.items(), key=lambda x: x[1], reverse=True)[:5]]

        return stats

    def get_model_statistics(self) -> dict:
        """Get structural statistics of the discovered Petri Net model."""
        if self.current_model is None:
            return {}
            
        net, initial_marking, final_marking = self.current_model
        
        return {
            'num_places': len(net.places),
            'num_transitions': len(net.transitions),
            'num_arcs': len(net.arcs),
            'discovery_algorithm': self.last_algorithm or 'Unknown',
            'discovery_time': self.last_discovery_time.strftime("%Y-%m-%d %H:%M:%S") if self.last_discovery_time else 'Unknown',
            'fitness': self.metrics.get('fitness'),
            'precision': self.metrics.get('precision')
        }

    def get_petri_bottlenecks(self) -> list:
        """Analyze bottlenecks based on Petri Net transitions in the log."""
        if self.log is None or self.current_model is None:
            return []
            
        try:
            df = pm4py.convert_to_dataframe(self.log)
            # Ensure sorting
            df = df.sort_values(['case:concept:name', 'time:timestamp'])
            
            # Calculate duration between activities in the same case
            df['prev_time'] = df.groupby('case:concept:name')['time:timestamp'].shift(1)
            df['waiting_time'] = (df['time:timestamp'] - df['prev_time']).dt.total_seconds()
            
            # Group by activity (transition in Petri Net context)
            bottlenecks = df.groupby('concept:name')['waiting_time'].agg(['mean', 'median', 'max', 'count']).dropna()
            
            # Sort by mean waiting time
            bottlenecks = bottlenecks.sort_values('mean', ascending=False).head(5)
            
            result = []
            for act, row in bottlenecks.iterrows():
                result.append({
                    'activity': act,
                    'avg_waiting_hours': round(row['mean'] / 3600, 2),
                    'median_waiting_hours': round(row['median'] / 3600, 2),
                    'max_waiting_hours': round(row['max'] / 3600, 2),
                    'frequency': int(row['count'])
                })
            return result
        except Exception:
            return []