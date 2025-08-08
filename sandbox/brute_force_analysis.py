def generate_test_cases():
    """Generate many test cases with different similarity levels"""
    import random
    import string
    
    test_cases = []
    
    # Base texts to work with
    base_texts = [
        "The quick brown fox jumps over the lazy dog",
        "Hello world this is a test message", 
        "Programming language syntax and semantics",
        "Machine learning artificial intelligence",
        "Data structures and algorithms analysis",
        "Software engineering best practices",
        "Network protocols and communication",
        "Database design and optimization",
        "Web development frontend backend",
        "Mobile application user interface"
    ]
    
    # Generate systematic cases
    for i, base_text in enumerate(base_texts):
        words = base_text.split()
        
        # Exact match
        test_cases.append({
            "name": f"EXACT_{i}",
            "text": base_text,
            "pattern": base_text,
            "replacement": "REPLACEMENT"
        })
        
        # Truncated versions (different lengths)
        for trunc_pct in [0.3, 0.5, 0.7, 0.9]:
            trunc_len = max(1, int(len(words) * trunc_pct))
            truncated = " ".join(words[:trunc_len])
            test_cases.append({
                "name": f"TRUNC_{i}_{int(trunc_pct*100)}",
                "text": base_text,
                "pattern": truncated,
                "replacement": "REPLACEMENT"
            })
        
        # Character substitutions (different rates)
        for sub_rate in [0.05, 0.1, 0.2, 0.3, 0.5]:
            modified = list(base_text)
            n_changes = max(1, int(len(modified) * sub_rate))
            positions = random.sample(range(len(modified)), min(n_changes, len(modified)))
            
            for pos in positions:
                if modified[pos].isalpha():
                    # Replace with a different letter
                    old_char = modified[pos]
                    new_char = random.choice([c for c in string.ascii_letters if c.lower() != old_char.lower()])
                    modified[pos] = new_char
                elif modified[pos] == ' ':
                    modified[pos] = '_'
            
            test_cases.append({
                "name": f"SUB_{i}_{int(sub_rate*100)}",
                "text": base_text,
                "pattern": "".join(modified),
                "replacement": "REPLACEMENT"
            })
        
        # Word rearrangements
        if len(words) >= 3:
            # Shuffle some words
            shuffled_words = words.copy()
            random.shuffle(shuffled_words[:3])  # Shuffle first 3 words
            test_cases.append({
                "name": f"SHUFFLE_{i}",
                "text": base_text,
                "pattern": " ".join(shuffled_words),
                "replacement": "REPLACEMENT"
            })
    
    # Add completely different cases
    different_patterns = [
        "Completely different text entirely",
        "Nothing in common whatsoever here", 
        "Totally unrelated content and words",
        "Different language structure syntax",
        "Alternative text with no similarity"
    ]
    
    for i, pattern in enumerate(different_patterns):
        for base_text in base_texts[:5]:  # Just use first 5 base texts
            test_cases.append({
                "name": f"DIFF_{i}",
                "text": base_text,
                "pattern": pattern,
                "replacement": "REPLACEMENT"
            })
    
    return test_cases

def test_threshold_accuracy_around_similarity():
    """Test threshold behavior with extensive data for graphical analysis"""
    print("\n" + "=" * 80) 
    print("BRUTE FORCE THRESHOLD-SIMILARITY CORRELATION ANALYSIS")
    print("=" * 80)
    
    # Generate extensive test cases
    test_cases = generate_test_cases()
    print(f"Generated {len(test_cases)} test cases")
    
    # Test multiple threshold values for each case
    test_thresholds = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    
    # CSV header for graphical analysis
    print("\nCSV DATA FOR GRAPHING:")
    print("case_name,calculated_similarity,threshold,expected_match,actual_match,match_result")
    
    total_tests = 0
    correct_predictions = 0
    
    for case in test_cases:
        # Calculate similarity for this case
        target_len = len(case['pattern'])
        target_substring = case['text'][:target_len] if target_len <= len(case['text']) else case['text']
        calculated_sim = estimate_similarity(target_substring, case['pattern'])
        
        # Test each threshold for this case
        for threshold in test_thresholds:
            total_tests += 1
            
            # Predict what should happen based on similarity calculation
            expected_match = should_replace(calculated_sim, threshold)
            
            # Test actual behavior
            try:
                q = QYR(case['text'])
                q.start()
                success, result = q.apply_patch_fuzzy(
                    case['pattern'],
                    case['replacement'], 
                    fuzzy_threshold=threshold,
                    max_level=3
                )
                actual_match = success
                
                # Determine match result
                if expected_match == actual_match:
                    match_result = "CORRECT"
                    correct_predictions += 1
                else:
                    match_result = "MISMATCH"
                
                # Print CSV data
                print(f"{case['name']},{calculated_sim:.4f},{threshold:.1f},{expected_match},{actual_match},{match_result}")
                
            except Exception as e:
                print(f"{case['name']},{calculated_sim:.4f},{threshold:.1f},{expected_match},ERROR,ERROR")
    
    # Summary statistics
    print(f"\n# SUMMARY STATISTICS")
    print(f"# Total tests: {total_tests}")
    print(f"# Correct predictions: {correct_predictions}")
    print(f"# Accuracy: {correct_predictions/total_tests*100:.1f}%")
    print(f"# Test cases: {len(test_cases)}")
    print(f"# Thresholds tested: {len(test_thresholds)}")
    
    # Distribution analysis
    print(f"\n# DISTRIBUTION ANALYSIS")
    similarity_ranges = [
        (0.0, 0.2, "VERY_LOW"),
        (0.2, 0.4, "LOW"),
        (0.4, 0.6, "MEDIUM"),
        (0.6, 0.8, "HIGH"), 
        (0.8, 1.0, "VERY_HIGH")
    ]
    
    for min_sim, max_sim, range_name in similarity_ranges:
        count = 0
        for case in test_cases:
            target_len = len(case['pattern'])
            target_substring = case['text'][:target_len] if target_len <= len(case['text']) else case['text']
            sim = estimate_similarity(target_substring, case['pattern'])
            if min_sim <= sim < max_sim:
                count += 1
        print(f"# {range_name} similarity ({min_sim}-{max_sim}): {count} cases")
    
    print(f"\n# DATA READY FOR GRAPHING:")
    print(f"# X-axis: calculated_similarity (column 2)")
    print(f"# Y-axis: threshold (column 3)")
    print(f"# Color/Shape: match_result (column 6) - CORRECT vs MISMATCH")
    print(f"# Filter: expected_match=True for replacement cases, False for skip cases")
