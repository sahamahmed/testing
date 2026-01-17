import pandas as pd
import os
import numpy as np
from decimal import Decimal, ROUND_HALF_UP

def trim_dataframe_values(df):
    """
    Trim whitespace from all string values in the dataframe.
    Special handling for employeeName to normalize spacing.
    """
    df_trimmed = df.copy()
    
    # Identify string/object columns
    string_cols = df_trimmed.select_dtypes(include=['object']).columns
    
    # Trim whitespace from string columns
    for col in string_cols:
        df_trimmed[col] = df_trimmed[col].astype(str).str.strip()
        # Convert back 'nan' strings to actual NaN
        df_trimmed[col] = df_trimmed[col].replace('nan', np.nan)
        
        # Special handling for employeeName - normalize spacing
        if 'employeeName' in col or 'employee_name' in col.lower():
            # Remove all spaces and convert to uppercase for comparison consistency
            df_trimmed[col] = df_trimmed[col].str.replace(' ', '').str.upper()
    
    return df_trimmed

def normalize_decimal_values(value):
    """
    Normalize decimal values to handle cases like 6657.76 vs 6657.7600
    Also rounds to 2 decimal places to treat 62.791668 and 62.79 as same
    """
    if pd.isna(value):
        return value
    
    try:
        # Try to convert to float and round to 2 decimal places
        float_val = float(value)
        # Round to 2 decimal places for monetary values
        normalized = round(float_val, 2)
        return normalized
    except (ValueError, TypeError):
        return value

def compare_csv_by_composite_key(file1_path, file2_path, key_columns=['agencyid', 'payPeriod', 'employeeNumber', 'categoryDescription', 'debitAmount', 'debitHours'], agency_id_offset=10000):
    """
    Compare two CSV files using composite key and find records with different values.
    All string values are trimmed before comparison.
    Special handling for debitAmount column to normalize decimal values.
    
    Args:
        file1_path (str): Path to first CSV file (redshift.csv)
        file2_path (str): Path to second CSV file (sync.csv)
        key_columns (list): List of column names to use as composite key
        agency_id_offset (int): Value to subtract from agencyid in redshift file before comparison
    
    Returns:
        dict: Contains different records, missing records, counts, and metadata
    """
    try:
        # Read CSV files - try different delimiters
        def read_csv_smart(file_path):
            # First try comma delimiter
            try:
                df = pd.read_csv(file_path)
                if len(df.columns) == 1 and '|' in df.columns[0]:
                    # If only 1 column and contains pipes, it's pipe-delimited
                    # Try different quoting options for pipe-delimited files
                    try:
                        df = pd.read_csv(file_path, delimiter='|', quotechar='"')
                    except:
                        try:
                            df = pd.read_csv(file_path, delimiter='|', quoting=1)  # QUOTE_ALL
                        except:
                            df = pd.read_csv(file_path, delimiter='|')
                return df
            except:
                # Try pipe delimiter with various quoting options
                try:
                    return pd.read_csv(file_path, delimiter='|', quotechar='"')
                except:
                    try:
                        return pd.read_csv(file_path, delimiter='|', quoting=1)  # QUOTE_ALL
                    except:
                        return pd.read_csv(file_path, delimiter='|')
        
        df1 = read_csv_smart(file1_path)
        df2 = read_csv_smart(file2_path)
        
        print(f"File 1 ({os.path.basename(file1_path)}): {len(df1)} records")
        print(f"File 2 ({os.path.basename(file2_path)}): {len(df2)} records")
        
        # Clean column names (remove extra spaces, quotes, etc.)
        df1.columns = df1.columns.str.strip().str.strip('"')
        df2.columns = df2.columns.str.strip().str.strip('"')
        
        # Trim all string values in both dataframes
        print("Trimming whitespace from all string values...")
        df1 = trim_dataframe_values(df1)
        df2 = trim_dataframe_values(df2)
        
        # Handle empty payPeriod values - replace empty strings with a placeholder
        for df in [df1, df2]:
            if 'payPeriod' in df.columns:
                # Replace empty strings and whitespace-only strings with 'EMPTY'
                df['payPeriod'] = df['payPeriod'].replace('', 'EMPTY')
                df['payPeriod'] = df['payPeriod'].fillna('EMPTY')
                # Also handle cases where it's just whitespace
                mask = df['payPeriod'].str.strip() == ''
                df.loc[mask, 'payPeriod'] = 'EMPTY'
        
        # Normalize debitAmount column if it exists
        debit_amount_col = None
        for col in df1.columns:
            if 'debitAmount' in col or 'debit_amount' in col.lower():
                debit_amount_col = col
                break
        
        if debit_amount_col:
            print(f"Found debitAmount column: '{debit_amount_col}' - normalizing decimal values")
            df1[debit_amount_col] = df1[debit_amount_col].apply(normalize_decimal_values)
            df2[debit_amount_col] = df2[debit_amount_col].apply(normalize_decimal_values)
        
        # Subtract agency_id_offset from agencyid in redshift file (df1)
        if 'agencyid' in df1.columns:
            print(f"Subtracting offset ({agency_id_offset}) from agencyid in redshift file...")
            df1['agencyid'] = pd.to_numeric(df1['agencyid'], errors='coerce')
            df1['agencyid'] = df1['agencyid'] - agency_id_offset
            df1['agencyid'] = df1['agencyid'].astype(int)
        
        # Check if key columns exist in both files
        missing_cols_file1 = [col for col in key_columns if col not in df1.columns]
        missing_cols_file2 = [col for col in key_columns if col not in df2.columns]
        
        if missing_cols_file1 or missing_cols_file2:
            print(f"Error: Key columns not found!")
            if missing_cols_file1:
                print(f"Missing in redshift.csv: {missing_cols_file1}")
                print(f"Available columns: {list(df1.columns)}")
            if missing_cols_file2:
                print(f"Missing in sync.csv: {missing_cols_file2}")
                print(f"Available columns: {list(df2.columns)}")
            return None
        
        print(f"Using composite key columns: {key_columns}")
        
        # Create composite key for both dataframes (already trimmed)
        df1['composite_key'] = df1[key_columns].astype(str).agg('|'.join, axis=1)
        df2['composite_key'] = df2[key_columns].astype(str).agg('|'.join, axis=1)
        
        # Check for duplicate composite keys within each file
        df1_dupes = df1[df1.duplicated(subset=['composite_key'], keep=False)]
        df2_dupes = df2[df2.duplicated(subset=['composite_key'], keep=False)]
        
        if len(df1_dupes) > 0:
            print(f"Warning: Found {len(df1_dupes)} duplicate composite key values in redshift.csv")
            print("Using first occurrence of each duplicate")
            
        if len(df2_dupes) > 0:
            print(f"Warning: Found {len(df2_dupes)} duplicate composite key values in sync.csv")
            print("Using first occurrence of each duplicate")
        
        # Remove duplicates, keeping first occurrence
        df1_clean = df1.drop_duplicates(subset=['composite_key'], keep='first')
        df2_clean = df2.drop_duplicates(subset=['composite_key'], keep='first')
        
        # Check column structure
        cols1 = set(df1_clean.columns)
        cols2 = set(df2_clean.columns)
        
        if cols1 != cols2:
            print(f"\nWarning: Column names don't match exactly!")
            print(f"Columns only in redshift.csv: {sorted(list(cols1 - cols2))}")
            print(f"Columns only in sync.csv: {sorted(list(cols2 - cols1))}")
            
            # Use common columns for comparison
            common_cols = sorted(list(cols1 & cols2))
            if not all(col in common_cols for col in key_columns):
                print(f"Error: Not all key columns {key_columns} are in common columns!")
                return None
            print(f"Using common columns for comparison: {len(common_cols)} columns")
            df1_clean = df1_clean[common_cols]
            df2_clean = df2_clean[common_cols]
        else:
            print(f"✓ Both files have matching columns: {len(cols1)} columns")
        
        # Set composite key as index for easier comparison
        df1_indexed = df1_clean.set_index('composite_key')
        df2_indexed = df2_clean.set_index('composite_key')
        
        # Find composite keys in each file
        keys_file1 = set(df1_indexed.index)
        keys_file2 = set(df2_indexed.index)
        
        # Find missing and common composite keys
        keys_only_in_file1 = keys_file1 - keys_file2
        keys_only_in_file2 = keys_file2 - keys_file1
        common_keys = keys_file1 & keys_file2
        
        print(f"\n=== COMPOSITE KEY ANALYSIS ===")
        print(f"Unique composite keys in redshift.csv: {len(keys_file1)}")
        print(f"Unique composite keys in sync.csv: {len(keys_file2)}")
        print(f"Common composite keys: {len(common_keys)}")
        print(f"Keys only in redshift.csv: {len(keys_only_in_file1)}")
        print(f"Keys only in sync.csv: {len(keys_only_in_file2)}")
        
        # Get records that exist only in one file
        records_only_in_file1 = df1_indexed.loc[list(keys_only_in_file1)] if keys_only_in_file1 else pd.DataFrame()
        records_only_in_file2 = df2_indexed.loc[list(keys_only_in_file2)] if keys_only_in_file2 else pd.DataFrame()
        
        # For common keys, compare column values
        different_records = []
        identical_records = []
        
        comparison_columns = [col for col in df1_indexed.columns if col not in key_columns]
        
        print(f"Comparing {len(common_keys)} common records...")
        
        for composite_key in common_keys:
            record1 = df1_indexed.loc[composite_key]
            record2 = df2_indexed.loc[composite_key]
            
            # Convert to string and handle NaN for comparison (values already trimmed)
            record1_str = record1.fillna('NaN').astype(str)
            record2_str = record2.fillna('NaN').astype(str)
            
            # Check if records are identical
            if record1_str.equals(record2_str):
                identical_records.append(composite_key)
            else:
                # Find which columns are different
                different_cols = []
                for col in comparison_columns:
                    val1 = str(record1[col]) if pd.notna(record1[col]) else 'NaN'
                    val2 = str(record2[col]) if pd.notna(record2[col]) else 'NaN'
                    
                    if val1 != val2:
                        different_cols.append({
                            'column': col,
                            'file1_value': record1[col],
                            'file2_value': record2[col]
                        })
                
                # Parse the composite key back to individual components
                key_parts = composite_key.split('|')
                key_dict = {key_columns[i]: key_parts[i] for i in range(len(key_columns))}
                
                different_records.append({
                    'composite_key': composite_key,
                    'key_components': key_dict,
                    'different_columns': different_cols,
                    'file1_record': record1,
                    'file2_record': record2
                })
        
        # Print summary
        print(f"\n=== RECORD COMPARISON SUMMARY ===")
        print(f"Records only in redshift.csv: {len(records_only_in_file1)}")
        print(f"Records only in sync.csv: {len(records_only_in_file2)}")
        print(f"Records with identical values: {len(identical_records)}")
        print(f"Records with different values: {len(different_records)}")
        print(f"Total records needing attention: {len(records_only_in_file1) + len(records_only_in_file2) + len(different_records)}")
        
        # Show sample of different records
        if different_records:
            print(f"\n=== SAMPLE RECORDS WITH DIFFERENT VALUES (showing first 3) ===")
            for i, diff_record in enumerate(different_records[:3]):
                print(f"\nComposite Key: {diff_record['composite_key']}")
                print(f"Key Components: {diff_record['key_components']}")
                print("Different columns:")
                for col_diff in diff_record['different_columns']:
                    val1 = repr(col_diff['file1_value'])
                    val2 = repr(col_diff['file2_value'])
                    print(f"  {col_diff['column']}: {val1} vs {val2}")
                if i < len(different_records) - 1:
                    print("-" * 50)
            
            if len(different_records) > 3:
                print(f"... and {len(different_records) - 3} more records with differences")
        
        # Return comprehensive results
        return {
            'key_columns': key_columns,
            'records_only_in_file1': records_only_in_file1,
            'records_only_in_file2': records_only_in_file2,
            'records_with_differences': different_records,
            'identical_records': identical_records,
            'file1_only_count': len(records_only_in_file1),
            'file2_only_count': len(records_only_in_file2),
            'different_values_count': len(different_records),
            'identical_count': len(identical_records),
            'common_keys_count': len(common_keys),
            'file1_total_records': len(df1),
            'file2_total_records': len(df2),
            'file1_unique_keys': len(keys_file1),
            'file2_unique_keys': len(keys_file2),
            'columns_compared': comparison_columns
        }
        
    except FileNotFoundError as e:
        print(f"Error: File not found - {e}")
        return None
    except pd.errors.EmptyDataError:
        print("Error: One of the CSV files is empty")
        return None
    except Exception as e:
        print(f"Error: {e}")
        return None

def analyze_column_differences(result):
    """
    Analyze which columns have the most differences.
    """
    if not result or not result['records_with_differences']:
        print("No column differences to analyze.")
        return
    
    print(f"\n=== COLUMN DIFFERENCE ANALYSIS ===")
    
    # Count differences per column
    column_diff_counts = {}
    
    for record in result['records_with_differences']:
        for col_diff in record['different_columns']:
            col_name = col_diff['column']
            if col_name not in column_diff_counts:
                column_diff_counts[col_name] = 0
            column_diff_counts[col_name] += 1
    
    # Sort by frequency
    sorted_diffs = sorted(column_diff_counts.items(), key=lambda x: x[1], reverse=True)
    
    print("Columns with differences (sorted by frequency):")
    for col_name, count in sorted_diffs:
        percentage = (count / len(result['records_with_differences'])) * 100
        print(f"  {col_name}: {count} records ({percentage:.1f}%)")

def save_comparison_results(result, folder_path, folder_name):
    """
    Save comparison results to CSV files in the specified folder.
    """
    if not result:
        return []
    
    saved_files = []
    output_prefix = os.path.join(folder_path, f"comparison_{folder_name}")
    
    # Save records only in redshift.csv
    if len(result['records_only_in_file1']) > 0:
        filename1 = f"{output_prefix}_only_in_redshift.csv"
        result['records_only_in_file1'].reset_index().to_csv(filename1, index=False)
        saved_files.append(filename1)
        print(f"  Saved: {os.path.basename(filename1)} ({len(result['records_only_in_file1'])} records)")
    
    # Save records only in sync.csv
    if len(result['records_only_in_file2']) > 0:
        filename2 = f"{output_prefix}_only_in_sync.csv"
        result['records_only_in_file2'].reset_index().to_csv(filename2, index=False)
        saved_files.append(filename2)
        print(f"  Saved: {os.path.basename(filename2)} ({len(result['records_only_in_file2'])} records)")
    
    # Save detailed differences
    if result['records_with_differences']:
        differences_data = []
        for record in result['records_with_differences']:
            base_row = {}
            
            # Add key components
            for key_col in result['key_columns']:
                base_row[key_col] = record['key_components'][key_col]
            
            # Add all redshift values with prefix
            for col in result['columns_compared']:
                base_row[f'redshift_{col}'] = record['file1_record'][col]
                base_row[f'sync_{col}'] = record['file2_record'][col]
            
            # Add difference indicators
            different_cols = [d['column'] for d in record['different_columns']]
            base_row['different_columns'] = ', '.join(different_cols)
            base_row['num_different_columns'] = len(different_cols)
            
            differences_data.append(base_row)
        
        df_differences = pd.DataFrame(differences_data)
        filename_diff = f"{output_prefix}_value_differences.csv"
        df_differences.to_csv(filename_diff, index=False)
        saved_files.append(filename_diff)
        print(f"  Saved: {os.path.basename(filename_diff)} ({len(df_differences)} records with side-by-side comparison)")
    
    # Save summary report
    summary_data = {
        'folder_name': folder_name,
        'redshift_total_records': result['file1_total_records'],
        'sync_total_records': result['file2_total_records'],
        'redshift_unique_keys': result['file1_unique_keys'],
        'sync_unique_keys': result['file2_unique_keys'],
        'common_keys': result['common_keys_count'],
        'only_in_redshift': result['file1_only_count'],
        'only_in_sync': result['file2_only_count'],
        'identical_records': result['identical_count'],
        'different_records': result['different_values_count'],
        'total_discrepancies': result['file1_only_count'] + result['file2_only_count'] + result['different_values_count']
    }
    
    summary_df = pd.DataFrame([summary_data])
    summary_file = f"{output_prefix}_summary.csv"
    summary_df.to_csv(summary_file, index=False)
    saved_files.append(summary_file)
    print(f"  Saved: {os.path.basename(summary_file)} (summary report)")
    
    return saved_files

def process_folder(folder_path):
    """
    Process a single folder containing redshift.csv and sync.csv files.
    """
    folder_name = os.path.basename(folder_path)
    redshift_file = os.path.join(folder_path, 'redshift.csv')
    sync_file = os.path.join(folder_path, 'sync.csv')
    
    print(f"\n{'='*60}")
    print(f"PROCESSING FOLDER: {folder_name}")
    print(f"{'='*60}")
    
    # Check if both files exist
    if not os.path.exists(redshift_file):
        print(f"❌ Error: redshift.csv not found in {folder_path}")
        return False
    
    if not os.path.exists(sync_file):
        print(f"❌ Error: sync.csv not found in {folder_path}")
        return False
    
    print(f"✓ Found both files: redshift.csv and sync.csv")
    
    # Compare the CSV files
    result = compare_csv_by_composite_key(redshift_file, sync_file, key_columns=['agencyid', 'payPeriod', 'employeeNumber', 'categoryDescription', 'debitAmount', 'debitHours'], agency_id_offset=10000)
    
    if result:
        # Analyze column differences
        analyze_column_differences(result)
        
        # Save results
        print(f"\nSaving comparison results to {folder_name}...")
        saved_files = save_comparison_results(result, folder_path, folder_name)
        print(f"✓ Saved {len(saved_files)} output files in {folder_name}")
        return True
    else:
        print(f"❌ Failed to compare files in {folder_name}")
        return False

def main():
    """
    Main function to process all folders in the current directory.
    """
    # Get the current script directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    print(f"Processing folders in: {script_dir}")
    
    # Find all subdirectories
    folders_to_process = []
    for item in os.listdir(script_dir):
        item_path = os.path.join(script_dir, item)
        if os.path.isdir(item_path):
            folders_to_process.append(item_path)
    
    if not folders_to_process:
        print("No folders found in the current directory.")
        return
    
    print(f"Found {len(folders_to_process)} folders to process:")
    for folder in folders_to_process:
        print(f"  - {os.path.basename(folder)}")
    
    # Process each folder
    successful_folders = 0
    failed_folders = 0
    
    for folder_path in sorted(folders_to_process):
        try:
            if process_folder(folder_path):
                successful_folders += 1
            else:
                failed_folders += 1
        except Exception as e:
            print(f"❌ Unexpected error processing {os.path.basename(folder_path)}: {e}")
            failed_folders += 1
    
    # Final summary
    print(f"\n{'='*60}")
    print(f"PROCESSING COMPLETE")
    print(f"{'='*60}")
    print(f"Successfully processed: {successful_folders} folders")
    print(f"Failed: {failed_folders} folders")
    print(f"Total: {len(folders_to_process)} folders")
    
    if successful_folders > 0:
        print(f"\n✓ Check each folder for comparison results files:")
        print(f"  - comparison_[folder_name]_only_in_redshift.csv")
        print(f"  - comparison_[folder_name]_only_in_sync.csv") 
        print(f"  - comparison_[folder_name]_value_differences.csv")
        print(f"  - comparison_[folder_name]_summary.csv")

if __name__ == "__main__":
    main()