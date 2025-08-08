#!/usr/bin/env python3
"""
Pytest-based tests for QYR fuzzy matching functionality
"""
import pytest
from qyr import QYR


def estimate_distance(a: str, b: str) -> float:
    """
    Restituisce la distanza tra a e b in [0.0,1.0] coerente con diff_match_patch:
    0.0 = identici (perfetto match), 1.0 = completamente diversi
    Basata su diff_main + diff_levenshtein.
    """
    from diff_match_patch import diff_match_patch
    dmp = diff_match_patch()
    dmp.Diff_Timeout = 0
    diffs = dmp.diff_main(a, b)
    levenshtein_dist = dmp.diff_levenshtein(diffs)
    max_len = max(len(a), len(b)) or 1
    return levenshtein_dist / max_len  # 0 = identici, 1 = massima distanza


def should_replace(distance: float, threshold: float) -> bool:
    """
    Restituisce True se il match dovrebbe essere accettato.
    Logica diff_match_patch: distance <= threshold
    distance: 0.0 = identici, 1.0 = completamente diversi
    threshold: distanza massima accettabile
    """
    return distance <= threshold


@pytest.fixture
def test_cases():
    """Test cases for fuzzy matching analysis"""
    return [
        # (text, search_pattern, replacement, description)
        (
            "The quick brown fox jumps over the lazy dog",
            "The quick brown fox",  # Exact match
            "A FAST RED ANIMAL",
            "Exact match"
        ),
        (
            "The quick brown fox jumps over the lazy dog", 
            "The qwick brown fox",  # 1 typo
            "A FAST RED ANIMAL",
            "1 character typo"
        ),
        (
            "The quick brown fox jumps over the lazy dog",
            "The qwick brawn fox",  # 2 typos
            "A FAST RED ANIMAL", 
            "2 character typos"
        ),
        (
            "The quick brown fox jumps over the lazy dog",
            "The qwick brawn fax jumps",  # Many typos
            "A FAST RED ANIMAL LEAPS",
            "Many character typos"
        ),
        (
            "function calculate_total_sum(param_a, param_b)",
            "function xalculate_yotal_zum(param_x, param_y)",  # Many substitutions
            "function compute_result(a, b)",
            "Many character substitutions"
        ),
        (
            "Hello world, this is a test message.",
            "Hello world, completely different text here.",  # Completely different
            "REPLACEMENT TEXT",
            "Completely different content"
        ),
        (
            "abcdefghijklmnopqrstuvwxyz",
            "abcdefghijklmnopqrstuvwxyz",  # Exact alphabet
            "ALPHABET",
            "Exact alphabet match"
        ),
        (
            "abcdefghijklmnopqrstuvwxyz", 
            "xbcdefghijklmnopqrstuvwxyz",  # First char different
            "ALPHABET",
            "1 character difference at start"
        ),
        (
            "abcdefghijklmnopqrstuvwxyz",
            "xbcxefxhijxlmnxpqrxtuvxxyz",  # Multiple X substitutions
            "ALPHABET", 
            "Multiple scattered substitutions"
        )
    ]


@pytest.fixture
def thresholds():
    """Threshold values to test"""
    return [0.0, 0.25, 0.5, 0.75, 1.0]


class TestFuzzyMatching:
    """Test class for fuzzy matching functionality"""

    def test_threshold_analysis(self, test_cases, thresholds, capsys):
        """Test fuzzy matching across multiple thresholds with detailed analysis"""
        
        print("\nFUZZY MATCHING THRESHOLD ANALYSIS (NEW DEFAULT: 0.4)")
        print("=" * 80)
        
        total_accuracy = []
        
        for i, (text, pattern, replacement, description) in enumerate(test_cases, 1):
            print(f"\nCase {i}: {description}")
            print(f"Text: '{text[:50]}{'...' if len(text) > 50 else ''}'")
            print(f"Pattern: '{pattern[:50]}{'...' if len(pattern) > 50 else ''}'")
            
            # Calculate distance (0=identical, 1=completely different)
            target_len = len(pattern)
            target_substring = text[:target_len] if target_len <= len(text) else text
            calculated_distance = estimate_distance(target_substring, pattern)
            print(f"Calculated distance: {calculated_distance:.3f} (0=identical, 1=different)")
            
            # Test all thresholds for this case
            results = []
            for threshold in thresholds:
                q = QYR(text)
                q.start()
                success, result = q.apply_patch_fuzzy(
                    pattern, replacement, replace_all=False, max_level=3, fuzzy_threshold=threshold
                )
                
                expected_by_distance = calculated_distance <= threshold
                results.append({
                    'threshold': threshold,
                    'success': success, 
                    'expected': expected_by_distance,
                    'correct_prediction': success == expected_by_distance
                })
            
            # Compact results summary
            print("Threshold results:")
            for r in results:
                status = "SUCCESS" if r['success'] else "FAILED"
                prediction = "CORRECT" if r['correct_prediction'] else "WRONG"
                expected_str = "SHOULD WORK" if r['expected'] else "SHOULD FAIL"
                
                if not r['correct_prediction']:
                    print(f"  {r['threshold']:4.2f}: {status:7s} | Expected: {expected_str} | Prediction: {prediction}")
                else:
                    print(f"  {r['threshold']:4.2f}: {status:7s} | {prediction}")
            
            # Overall analysis for this case
            correct_predictions = sum(1 for r in results if r['correct_prediction'])
            total_predictions = len(results)
            accuracy = correct_predictions / total_predictions * 100
            total_accuracy.append(accuracy)
            
            print(f"  -> Prediction accuracy: {correct_predictions}/{total_predictions} ({accuracy:.0f}%)")
            print("-" * 60)
        
        # Overall test assertions
        overall_accuracy = sum(total_accuracy) / len(total_accuracy)
        print(f"\nOverall prediction accuracy: {overall_accuracy:.1f}%")
        
        # Assert that our prediction accuracy is reasonable (should be > 80%)
        assert overall_accuracy > 80, f"Prediction accuracy too low: {overall_accuracy:.1f}%"

    def test_new_default_threshold(self, capsys):
        """Test that the new default threshold (0.4) works correctly"""
        
        print("\n" + "=" * 80)
        print("TESTING NEW DEFAULT THRESHOLD (0.4)")
        print("=" * 80)
        
        # Test case that should be affected by the change from 0.75 to 0.4
        text = "The quick brown fox jumps over the lazy dog"
        pattern = "The qxick bxw fx jxps xvr"  # Many scattered substitutions
        replacement = "REPLACEMENT"
        
        distance = estimate_distance(text[:len(pattern)], pattern)
        print(f"Test case: Distance {distance:.3f}")
        print(f"With old default (0.75): should WORK (distance < 0.75)")
        print(f"With new default (0.4):  should {'WORK' if distance <= 0.4 else 'FAIL'} (distance {'<=' if distance <= 0.4 else '>'} 0.4)") 
        print(f"This should demonstrate the effect of threshold change")
        print()
        
        # Test with explicit new default
        q1 = QYR(text)
        q1.start()
        success1, result1 = q1.apply_patch_fuzzy(pattern, replacement)  # Uses new default 0.4
        
        # Test with explicit old default
        q2 = QYR(text)
        q2.start() 
        success2, result2 = q2.apply_patch_fuzzy(pattern, replacement, fuzzy_threshold=0.75)
        
        print(f"New default (0.4): {'SUCCESS' if success1 else 'FAILED'}")
        if success1:
            print(f"  Result: '{result1}'")
        else:
            print(f"  No change: '{text}'")
            
        print(f"Old default (0.75): {'SUCCESS' if success2 else 'FAILED'}")
        if success2:
            print(f"  Result: '{result2}'")
        else:
            print(f"  No change: '{text}'")
        
        if success1 == success2:
            print("SAME BEHAVIOR - default change had no effect on this case")
        else:
            print("DIFFERENT BEHAVIOR - default change is working!")
            print(f"The new threshold (0.4) is more conservative than the old one (0.75)")
        
        # Assertions
        if distance > 0.4:
            # If distance > 0.4, new default should fail, old should succeed
            assert not success1, "New default (0.4) should have failed for high distance case"
            assert success2, "Old default (0.75) should have succeeded for this case"
            assert success1 != success2, "Defaults should behave differently"
        else:
            # If distance <= 0.4, both should succeed
            assert success1, "New default should work for low distance case"
            assert success2, "Old default should work for low distance case"

    def test_edge_cases(self):
        """Test edge cases like perfect matches and completely different text"""
        
        # Perfect match
        q1 = QYR("Hello world")
        q1.start()
        success, result = q1.apply_patch_fuzzy("Hello world", "REPLACEMENT")
        assert success, "Perfect match should always work"
        assert "REPLACEMENT" in result
        
        # Completely different - should fail with default threshold
        q2 = QYR("Hello world")
        q2.start()
        success, result = q2.apply_patch_fuzzy("Completely different text", "REPLACEMENT")
        # With default 0.4, this should fail (distance will be high)
        distance = estimate_distance("Hello world", "Completely different text")
        expected_success = distance <= 0.4
        assert success == expected_success, f"Behavior should match distance calculation"

    def test_distance_calculation_consistency(self):
        """Test that our distance calculation is consistent"""
        
        # Perfect match should have distance 0
        assert estimate_distance("test", "test") == 0.0
        
        # Completely different should have high distance
        distance = estimate_distance("abc", "xyz")
        assert distance > 0.5, "Completely different strings should have high distance"
        
        # Small changes should have small distance
        distance = estimate_distance("test", "tEst")  # Case change
        assert 0 < distance < 0.3, "Small changes should have small distance"


if __name__ == "__main__":
    # Run with verbose output to see the beautiful logs
    pytest.main([__file__, "-v", "-s"])