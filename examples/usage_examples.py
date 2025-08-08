#!/usr/bin/env python3
"""
Complete usage examples for the QYR library
Demonstrates both direct usage and queue-based batch operations
"""

import sys
import os
import time

# Add the src directory to the path so we can import qyr
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from qyr import QYR

# =============================================================================
# BASIC EXAMPLES (Direct Usage)
# =============================================================================

def example_basic_replacement():
    """Example 1: Basic direct replacement"""
    print("=" * 60)
    print("BASIC EXAMPLE 1: Direct Text Replacement")
    print("=" * 60)
    
    text = "Hello world, this is a test message."
    
    q = QYR(text)
    q.start()
    
    success, result = q.apply_patch_fuzzy("world", "universe")
    
    print(f"Original: {text}")
    print(f"Result:   {result}")
    print(f"Success:  {success}")
    print(f"Strategy: {q.get_log()[-1]['patch_text']}")
    print()

def example_fuzzy_with_typos():
    """Example 2: Fuzzy replacement with configurable threshold"""
    print("=" * 60)
    print("BASIC EXAMPLE 2: Fuzzy Replacement with Typos")
    print("=" * 60)
    
    text = "The quick brown fox jumps over the lazy dog"
    pattern = "The qwick brown fox"  # Contains typo: u->w
    replacement = "A FAST RED ANIMAL"
    
    q = QYR(text)
    q.start()
    
    # Test with default threshold (0.4)
    success, result = q.apply_patch_fuzzy(pattern, replacement)
    
    print(f"Original: {text}")
    print(f"Pattern:  {pattern} (contains typo)")
    print(f"Result:   {result}")
    print(f"Success:  {success}")
    print(f"Strategy: {q.get_log()[-1]['patch_text']}")
    print()

# =============================================================================
# ADVANCED EXAMPLES (Queue-Based Batch Operations)
# =============================================================================

def example_batch_refactoring():
    """Example 3: Batch code refactoring using queue"""
    print("=" * 60)
    print("ADVANCED EXAMPLE 1: Batch Code Refactoring (Queue)")
    print("=" * 60)
    
    code = """
class UserService:
    def getUserData(self, userId):
        data = self.database.fetch_user(userId)
        return self.processUserData(data)
    
    def processUserData(self, userData):
        return {"user": userData, "processed": True}
"""
    
    q = QYR(code)
    
    # Queue multiple refactoring operations
    q.enqueue_patch({
        'original_snippet': 'getUserData',
        'modified_snippet': 'get_user_data'
    })
    q.enqueue_patch({
        'original_snippet': 'userId',
        'modified_snippet': 'user_id'
    })
    q.enqueue_patch({
        'original_snippet': 'processUserData',
        'modified_snippet': 'process_user_data'
    })
    q.enqueue_patch({
        'original_snippet': 'userData',
        'modified_snippet': 'user_data'
    })
    
    print(f"Queued patches: {q.status()}")
    
    # Process all patches
    q.start()
    time.sleep(0.1)  # Allow processing
    
    final_result = q.get_text()
    
    print("Original code:")
    print(code)
    print("After batch refactoring:")
    print(final_result)
    
    # Show log of operations
    print("Operations performed:")
    for i, log_entry in enumerate(q.get_log(), 1):
        if log_entry['mode'] != 'failure':
            print(f"{i}. {log_entry['patch_text']}")
    print()

def example_controlled_processing():
    """Example 4: Controlled batch processing with pause/resume"""
    print("=" * 60)
    print("ADVANCED EXAMPLE 2: Controlled Processing (Pause/Resume)")
    print("=" * 60)
    
    text = "LineA\nLineB target\nLineC"
    
    q = QYR(text)
    
    # Queue multiple patches
    patches = [
        {'original_snippet': 'LineA', 'modified_snippet': 'LINE_A'},
        {'original_snippet': 'target', 'modified_snippet': 'TARGET'},
        {'original_snippet': 'LineC', 'modified_snippet': 'LINE_C'},
    ]
    
    for patch in patches:
        q.enqueue_patch(patch)
    
    print(f"Initial: {q.status()}")
    print(f"Text: {repr(text)}")
    
    # Process only 2 patches, then pause
    q.start(count=2)
    time.sleep(0.1)
    
    partial_result = q.get_text()
    print(f"After 2 patches: {q.status()}")
    print(f"Partial result: {repr(partial_result)}")
    
    # Resume and process remaining
    q.start()
    time.sleep(0.1)
    
    final_result = q.get_text()
    print(f"Final: {q.status()}")
    print(f"Final result: {repr(final_result)}")
    print()

def example_windowed_operations():
    """Example 5: Window-based operations for precise targeting"""
    print("=" * 60)
    print("ADVANCED EXAMPLE 3: Window-Based Operations")
    print("=" * 60)
    
    code = """
def function_one():
    variable = "value"
    return variable

def function_two(): 
    variable = "different"
    return variable
"""
    
    q = QYR(code)
    
    # Use window-based replacement to target specific function
    q.enqueue_patch({
        'original_snippet': 'variable = "value"',
        'modified_snippet': 'result = "updated_value"',
        'start_line': 1,  # Target first function only
        'radius': 2
    })
    
    q.enqueue_patch({
        'original_snippet': 'return variable',
        'modified_snippet': 'return result',
        'start_line': 1,  # Target first function only
        'radius': 2
    })
    
    q.start()
    time.sleep(0.1)
    
    result = q.get_text()
    
    print("Original code:")
    print(code)
    print("After windowed operations:")
    print(result)
    
    print("Operations log:")
    for log_entry in q.get_log():
        if log_entry['mode'] != 'failure':
            print(f"- {log_entry['patch_text']}")
    print()

def example_strategy_control():
    """Example 6: Strategy-level control in batch operations"""
    print("=" * 60)
    print("ADVANCED EXAMPLE 4: Strategy Control")
    print("=" * 60)
    
    text = "Hello    world   with   spacing"
    
    q = QYR(text)
    
    # Queue patches with different strategy requirements
    q.enqueue_patch({
        'original_snippet': 'Hello world',  # Needs whitespace normalization
        'modified_snippet': 'Greetings universe',
        'max_level': 2,  # Allow whitespace normalization
        'fuzzy_threshold': 0.4
    })
    
    q.enqueue_patch({
        'original_snippet': 'with spacing',  # Exact match
        'modified_snippet': 'without gaps',
        'max_level': 1  # Exact only
    })
    
    q.start()
    time.sleep(0.1)
    
    result = q.get_text()
    
    print(f"Original: {repr(text)}")
    print(f"Result:   {repr(result)}")
    
    print("Strategy analysis:")
    for i, log_entry in enumerate(q.get_log(), 1):
        if log_entry['mode'] != 'failure':
            print(f"{i}. {log_entry['patch_text']}")
    print()

# =============================================================================
# MAIN EXECUTION
# =============================================================================

if __name__ == "__main__":
    print("QYR Library - Complete Usage Examples")
    print("This demonstrates both direct usage and advanced queue-based operations")
    print()
    
    # Basic examples (direct usage)
    example_basic_replacement()
    example_fuzzy_with_typos()
    
    # Advanced examples (queue-based)
    example_batch_refactoring()
    example_controlled_processing()
    example_windowed_operations()
    example_strategy_control()
    
    print("=" * 60)
    print("All examples completed!")
    print("Key takeaways:")
    print("- Use apply_patch_fuzzy() for simple, direct replacements")
    print("- Use enqueue_patch() + start() for batch operations")
    print("- Queue allows pause/resume and fine-grained control")
    print("- Window operations enable precise targeting")
    print("- Strategy levels and thresholds provide flexibility")