import pandas as pd
import sys
import numpy as np

def adjust_column_by_offset(df, column_name='agencyID', offset=10000, preserve_non_numeric=True):
    """
    Subtract a numeric offset from a column in a dataframe.

    - Tries to convert column to numeric; if conversion fails for some rows:
      - When preserve_non_numeric=True, leaves those original values unchanged.
      - Otherwise, sets them to NaN after subtraction attempt.
    - Returns the modified dataframe (inplace update).
    """
    if column_name not in df.columns:
        print(f"Note: Column '{column_name}' not found. Skipping offset adjustment.")
        return df

    original_series = df[column_name]
    numeric_series = pd.to_numeric(original_series, errors='coerce')
    adjusted_numeric = numeric_series - offset

    if preserve_non_numeric:
        # Keep original values where numeric conversion failed
        df[column_name] = np.where(numeric_series.notna(), adjusted_numeric, original_series)
    else:
        df[column_name] = adjusted_numeric

    # Simple summary
    failed_count = numeric_series.isna().sum()
    total_count = len(df)
    print(
        f"Applied offset {-offset} to '{column_name}' in File 1: "
        f"{total_count - failed_count} adjusted, {failed_count} non-numeric preserved."
    )
    return df

def debug_csv_structure(file_path):
    """
    Debug function to examine CSV structure and column names.
    """
    try:
        # Try different delimiters
        def read_csv_smart(file_path):
            # First try comma delimiter
            try:
                df = pd.read_csv(file_path)
                if len(df.columns) == 1 and '|' in df.columns[0]:
                    # If only 1 column and contains pipes, it's pipe-delimited
                    print(f"Detected pipe-delimited file, re-reading with '|' delimiter...")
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
                print(f"Trying pipe delimiter with different quoting options...")
                try:
                    return pd.read_csv(file_path, delimiter='|', quotechar='"')
                except:
                    try:
                        return pd.read_csv(file_path, delimiter='|', quoting=1)  # QUOTE_ALL
                    except:
                        return pd.read_csv(file_path, delimiter='|')
        
        df = read_csv_smart(file_path)
        print(f"\n=== DEBUG: {file_path} ===")
        print(f"Shape: {df.shape}")
        print(f"Number of columns: {len(df.columns)}")
        
        # Clean column names for display
        df.columns = df.columns.str.strip().str.strip('"')
        
        print("\nColumn names (with index):")
        for i, col in enumerate(df.columns):
            print(f"  {i+1:2d}: '{col}' (length: {len(col)})")
        
        # Show first few rows to verify parsing
        if len(df) > 0:
            print(f"\nFirst few rows:")
            print(df.head(2).to_string())
        
        # Look for key component variations
        agency_cols = [col for col in df.columns if 'agency' in col.lower() and 'id' in col.lower()]
        month_cols = [col for col in df.columns if 'month' in col.lower()]
        year_cols = [col for col in df.columns if 'year' in col.lower()]
        
        if agency_cols:
            print(f"\nFound potential agency ID columns: {agency_cols}")
        if month_cols:
            print(f"Found potential month columns: {month_cols}")
        if year_cols:
            print(f"Found potential year columns: {year_cols}")
        
        return df
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
        return None

def trim_dataframe_values(df):
    """
    Trim whitespace from all string values in the dataframe.
    """
    df_trimmed = df.copy()
    
    # Identify string/object columns
    string_cols = df_trimmed.select_dtypes(include=['object']).columns
    
    # Trim whitespace from string columns
    for col in string_cols:
        df_trimmed[col] = df_trimmed[col].astype(str).str.strip()
        # Convert back 'nan' strings to actual NaN
        df_trimmed[col] = df_trimmed[col].replace('nan', np.nan)
    
    return df_trimmed

def compare_csv_by_composite_key(file1_path, file2_path, key_columns=['paymentid'], agency_id_offset=10000):
    """
    Compare two CSV files using composite key and find records with different values.
    All string values are trimmed before comparison.
    
    Args:
        file1_path (str): Path to first CSV file
        file2_path (str): Path to second CSV file
        key_columns (list): List of column names to use as composite key
    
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
        
        print(f"File 1 ({file1_path}): {len(df1)} records")
        print(f"File 2 ({file2_path}): {len(df2)} records")
        
        # Clean column names (remove extra spaces, quotes, etc.)
        df1.columns = df1.columns.str.strip().str.strip('"')
        df2.columns = df2.columns.str.strip().str.strip('"')
        
        # Trim all string values in both dataframes
        print("Trimming whitespace from all string values...")
        df1 = trim_dataframe_values(df1)
        df2 = trim_dataframe_values(df2)

        # Adjust agencyID in File 1 before any composite key creation/comparison
        df1 = adjust_column_by_offset(df1, column_name='agencyID', offset=agency_id_offset, preserve_non_numeric=True)
        
        # Check if key columns exist in both files
        missing_cols_file1 = [col for col in key_columns if col not in df1.columns]
        missing_cols_file2 = [col for col in key_columns if col not in df2.columns]
        
        if missing_cols_file1:
            print(f"Error: Key columns {missing_cols_file1} not found in File 1")
            print(f"Available columns in File 1:")
            for i, col in enumerate(df1.columns):
                print(f"  {i+1}: '{col}'")
            
            # Try to find similar column names for each missing column
            for missing_col in missing_cols_file1:
                similar_cols = [col for col in df1.columns if missing_col.lower() in col.lower() or col.lower() in missing_col.lower()]
                if similar_cols:
                    print(f"Similar columns found for '{missing_col}': {similar_cols}")
                    suggested_col = similar_cols[0]
                    use_suggestion = input(f"Use '{suggested_col}' instead of '{missing_col}'? (y/n): ").lower().strip()
                    if use_suggestion == 'y':
                        # Replace the missing column with suggested column
                        key_columns = [suggested_col if col == missing_col else col for col in key_columns]
                    else:
                        return None
                else:
                    print(f"No similar columns found for '{missing_col}'")
                    return None
            
        if missing_cols_file2:
            print(f"Error: Key columns {missing_cols_file2} not found in File 2")
            print(f"Available columns in File 2:")
            for i, col in enumerate(df2.columns):
                print(f"  {i+1}: '{col}'")
            
            # Try to find similar column names for each missing column
            for missing_col in missing_cols_file2:
                similar_cols = [col for col in df2.columns if missing_col.lower() in col.lower() or col.lower() in missing_col.lower()]
                if similar_cols:
                    print(f"Similar columns found for '{missing_col}': {similar_cols}")
                    suggested_col = similar_cols[0]
                    use_suggestion = input(f"Use '{suggested_col}' instead of '{missing_col}'? (y/n): ").lower().strip()
                    if use_suggestion == 'y':
                        # Replace the missing column with suggested column
                        key_columns = [suggested_col if col == missing_col else col for col in key_columns]
                    else:
                        return None
                else:
                    print(f"No similar columns found for '{missing_col}'")
                    return None
        
        print(f"Using composite key columns: {key_columns}")
        
        # Create composite key for both dataframes (already trimmed)
        df1['composite_key'] = df1[key_columns].astype(str).agg('|'.join, axis=1)
        df2['composite_key'] = df2[key_columns].astype(str).agg('|'.join, axis=1)
        
        # Check for duplicate composite keys within each file
        df1_dupes = df1[df1.duplicated(subset=['composite_key'], keep=False)]
        df2_dupes = df2[df2.duplicated(subset=['composite_key'], keep=False)]
        
        if len(df1_dupes) > 0:
            print(f"Warning: Found {len(df1_dupes)} duplicate composite key values in File 1")
            print("Sample duplicates:")
            for i, (idx, row) in enumerate(df1_dupes.head(3).iterrows()):
                key_vals = [str(row[col]) for col in key_columns]
                print(f"  {' | '.join(key_vals)}")
            print("Using first occurrence of each duplicate")
            
        if len(df2_dupes) > 0:
            print(f"Warning: Found {len(df2_dupes)} duplicate composite key values in File 2")
            print("Sample duplicates:")
            for i, (idx, row) in enumerate(df2_dupes.head(3).iterrows()):
                key_vals = [str(row[col]) for col in key_columns]
                print(f"  {' | '.join(key_vals)}")
            print("Using first occurrence of each duplicate")
        
        # Remove duplicates, keeping first occurrence
        df1_clean = df1.drop_duplicates(subset=['composite_key'], keep='first')
        df2_clean = df2.drop_duplicates(subset=['composite_key'], keep='first')
        
        # Check column structure
        cols1 = set(df1_clean.columns)
        cols2 = set(df2_clean.columns)
        
        if cols1 != cols2:
            print(f"\nWarning: Column names don't match exactly!")
            print(f"File 1 columns: {sorted(list(cols1))}")
            print(f"File 2 columns: {sorted(list(cols2))}")
            print(f"Columns only in File 1: {sorted(list(cols1 - cols2))}")
            print(f"Columns only in File 2: {sorted(list(cols2 - cols1))}")
            
            # Use common columns for comparison
            common_cols = sorted(list(cols1 & cols2))
            if not all(col in common_cols for col in key_columns):
                print(f"Error: Not all key columns {key_columns} are in common columns!")
                return None
            print(f"Using common columns for comparison: {common_cols}")
            df1_clean = df1_clean[common_cols]
            df2_clean = df2_clean[common_cols]
        else:
            print(f"✓ Both files have matching columns: {sorted(list(cols1))}")
        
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
        print(f"Unique composite keys in File 1: {len(keys_file1)}")
        print(f"Unique composite keys in File 2: {len(keys_file2)}")
        print(f"Common composite keys: {len(common_keys)}")
        print(f"Composite keys only in File 1: {len(keys_only_in_file1)}")
        print(f"Composite keys only in File 2: {len(keys_only_in_file2)}")
        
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
        print(f"Records only in File 1: {len(records_only_in_file1)}")
        print(f"Records only in File 2: {len(records_only_in_file2)}")
        print(f"Records with identical values: {len(identical_records)}")
        print(f"Records with different values: {len(different_records)}")
        print(f"Total records needing attention: {len(records_only_in_file1) + len(records_only_in_file2) + len(different_records)}")
        
        # Show sample of different records
        if different_records:
            print(f"\n=== SAMPLE RECORDS WITH DIFFERENT VALUES ===")
            for i, diff_record in enumerate(different_records[:3]):  # Show first 3
                print(f"\nComposite Key: {diff_record['composite_key']}")
                print(f"Key Components: {diff_record['key_components']}")
                print("Different columns:")
                for col_diff in diff_record['different_columns']:
                    val1 = repr(col_diff['file1_value'])  # Use repr to show whitespace differences
                    val2 = repr(col_diff['file2_value'])
                    print(f"  {col_diff['column']}: {val1} vs {val2}")
                if i < len(different_records) - 1:
                    print("-" * 50)
            
            if len(different_records) > 3:
                print(f"... and {len(different_records) - 3} more records with differences")
        
        # Show sample of missing records
        if len(records_only_in_file1) > 0:
            print(f"\n=== SAMPLE RECORDS ONLY IN FILE 1 ===")
            print(records_only_in_file1.head(3).to_string())
            if len(records_only_in_file1) > 3:
                print(f"... and {len(records_only_in_file1) - 3} more records")
        
        if len(records_only_in_file2) > 0:
            print(f"\n=== SAMPLE RECORDS ONLY IN FILE 2 ===")
            print(records_only_in_file2.head(3).to_string())
            if len(records_only_in_file2) > 3:
                print(f"... and {len(records_only_in_file2) - 3} more records")
        
        # Return comprehensive results
        return {
            'key_columns': key_columns,
            'agency_id_offset': agency_id_offset,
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

def save_comparison_results(result, output_prefix="comparison"):
    """
    Save comparison results to CSV files.
    """
    if not result:
        return
    
    saved_files = []
    
    # Save records only in file 1
    if len(result['records_only_in_file1']) > 0:
        filename1 = f"{output_prefix}_only_in_file1.csv"
        result['records_only_in_file1'].reset_index().to_csv(filename1, index=False)
        saved_files.append(filename1)
        print(f"Saved: {filename1} ({len(result['records_only_in_file1'])} records)")
    
    # Save records only in file 2
    if len(result['records_only_in_file2']) > 0:
        filename2 = f"{output_prefix}_only_in_file2.csv"
        result['records_only_in_file2'].reset_index().to_csv(filename2, index=False)
        saved_files.append(filename2)
        print(f"Saved: {filename2} ({len(result['records_only_in_file2'])} records)")
    
    # Save detailed differences
    if result['records_with_differences']:
        differences_data = []
        for record in result['records_with_differences']:
            base_row = {}
            
            # Add key components
            for key_col in result['key_columns']:
                base_row[key_col] = record['key_components'][key_col]
            
            # Add all file1 values with prefix
            for col in result['columns_compared']:
                base_row[f'file1_{col}'] = record['file1_record'][col]
                base_row[f'file2_{col}'] = record['file2_record'][col]
            
            # Add difference indicators
            different_cols = [d['column'] for d in record['different_columns']]
            base_row['different_columns'] = ', '.join(different_cols)
            base_row['num_different_columns'] = len(different_cols)
            
            differences_data.append(base_row)
        
        df_differences = pd.DataFrame(differences_data)
        filename_diff = f"{output_prefix}_value_differences.csv"
        df_differences.to_csv(filename_diff, index=False)
        saved_files.append(filename_diff)
        print(f"Saved: {filename_diff} ({len(df_differences)} records with side-by-side comparison)")
    
    return saved_files

def main():
    """
    Main function to run the CSV comparison by composite key.
    """
    
    # Default composite key columns
    # default_key_columns = ['actagencyname', 'actmonth', 'actYear', 'actnewbusinesscount', 'actagencyfee', 'actDate']
    # default_key_columns = ['sortMonthNum','actYear','agencyID','actnewbusinesscount', 'debitAmount', 'debitHours', 'payrollPerPolicy', 'overtimeHoursPerPolicy']
    default_key_columns = ['sortMonthNum','actYear','agencyID','actnewbusinesscount', 'debitAmount', 'debitHours', 'payrollPerPolicy', 'overtimeHoursPerPolicy']
    default_agency_offset = 10000

    # Method 1: Command line arguments
    if len(sys.argv) >= 3:
        file1 = sys.argv[1]
        file2 = sys.argv[2]
        if len(sys.argv) > 3:
            # Parse additional key columns from command line
            key_columns = sys.argv[3].split(',')
        else:
            key_columns = default_key_columns
        # Optional fourth argument: agencyID offset to subtract from File 1
        if len(sys.argv) > 4:
            try:
                default_agency_offset = int(sys.argv[4])
            except ValueError:
                try:
                    default_agency_offset = float(sys.argv[4])
                except ValueError:
                    print(f"Warning: Unable to parse agency offset '{sys.argv[4]}', using default {default_agency_offset}.")
    else:
        # Method 2: Hardcoded file paths (modify these)
        file1 = "file1.csv"    # Replace with your first CSV file path
        file2 = "file2.csv"    # Replace with your second CSV file path
        key_columns = default_key_columns
        print(f"Default agencyID offset: subtract {default_agency_offset} from File 1 before comparison.")
        
        print("Usage: python script.py <file1.csv> <file2.csv> [key_column1,key_column2,...]")
        print(f"Using default files: {file1}, {file2}")
        print(f"Using composite key columns: {key_columns}")
        print("Modify the file paths in the script or use command line arguments\n")
    
    # Debug CSV structure first
    debug_choice = input("Debug CSV structure first? (y/n): ").lower().strip()
    if debug_choice == 'y':
        print("Analyzing CSV structure...")
        debug_csv_structure(file1)
        debug_csv_structure(file2)
        
        # Allow user to specify correct column names
        new_keys = input(f"\nEnter composite key column names separated by commas (or press Enter to use '{','.join(key_columns)}'): ").strip()
        if new_keys:
            key_columns = [col.strip() for col in new_keys.split(',')]
    
    # Allow changing the agencyID offset dynamically
    offset_entry = input(f"Enter agencyID offset to subtract from File 1 (default {default_agency_offset}): ").strip()
    if offset_entry:
        try:
            default_agency_offset = int(offset_entry)
        except ValueError:
            try:
                default_agency_offset = float(offset_entry)
            except ValueError:
                print(f"Warning: '{offset_entry}' is not a number. Using {default_agency_offset}.")
    
    # Compare the CSV files
    result = compare_csv_by_composite_key(file1, file2, key_columns, agency_id_offset=default_agency_offset)
    
    if result:
        # Analyze column differences
        analyze_column_differences(result)
        
        # Ask if user wants to save results
        save_output = input("\nSave comparison results to CSV files? (y/n): ").lower().strip()
        if save_output == 'y':
            saved_files = save_comparison_results(result)
            if saved_files:
                print(f"\nSaved {len(saved_files)} output files.")

if __name__ == "__main__":
    main()