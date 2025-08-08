# qyr/core.py
import time
import threading
import queue
#import debugpy
from typing import List, Dict, Tuple, Optional
from diff_match_patch import diff_match_patch

class PatchWorker:
    """
    Background worker that consumes patch requests from a queue,
    applies them via the QYR instance, and logs failures.
    """
    def __init__(self, patcher: 'QYR'):
        self.patcher = patcher
        self._q = queue.Queue()            # thread-safe FIFO
        self._pause = threading.Event()    # controls pause/resume
        self._pause.clear()                # start paused
        self._limit: Optional[int] = None
        self._processed: int = 0
        self._thread = threading.Thread(
            target=self._run,
            name="PatchWorker",
            daemon=True                    # won't block process exit
        )
        self._thread.start()

    def enqueue(self, patch_data: Dict):
        """Add a patch dict to the queue."""
        self._q.put(patch_data)

    def start(self, count: Optional[int] = None):
        self._processed = 0
        self._limit = count
        self._pause.set()

    def stop(self):
        """Pause processing; queue can still accept new patches."""
        self._pause.clear()

    def status(self) -> str:
        """Return paused/running state and pending count."""
        #print("Queue size:", self._q.qsize())
        return f"Paused: {not self._pause.is_set()}, Pending: {self._q.qsize()}"

    def _run(self):
        """Worker loop: wait for resume, get, process, log failures without infinite retry."""
        # try:
        #     debugpy.debug_this_thread()
        # except ConnectionRefusedError:
        #     pass
        while True:
            # Pause here until start() is called
            self._pause.wait()               # block here if paused
            # Then consume the next patch
            patch_data = self._q.get()       # block until patch available
            
            try:
                # execution will stop here in your IDE
                success, _ = self.patcher.apply_patch_auto(patch_data)
            except Exception as exc:
                success = False
                # log exception
                self.patcher.log.append({
                    'timestamp': time.time(),
                    'mode': 'worker-exception',
                    'patch': patch_data,
                    'error': str(exc)
                })
            if not success:
                # log failure (no re-queue to avoid infinite loops)
                self.patcher.log.append({
                    'timestamp': time.time(),
                    'mode': 'failure',
                    'patch': patch_data
                })
            self._q.task_done()
            self._processed += 1
            if self._limit is not None and self._processed >= self._limit:
                self._pause.clear()

class QYR:
    def __init__(self, initial_text: str):
        self.original_text = initial_text
        self.current_text = initial_text
        self.dmp = diff_match_patch()
        self.log: List[Dict] = []
        # integrate worker
        self._worker = PatchWorker(self)

    def start(self, count: Optional[int] = None):
        self._worker.start(count)

    def stop(self):
        """Pause queue processing; can still enqueue."""
        self._worker.stop()

    def status(self) -> str:
        """Return running status and pending patches."""
        return self._worker.status()

    def save_to_file(self, path: str):
        """Save the current text to a file."""
        with open(path, 'w', encoding='utf-8') as f:
            f.write(self.current_text)

    def get_text(self) -> str:
        """Get the current full text."""
        return self.current_text
    
    def get_log(self) -> List[Dict]:
        """Retrieve the full patch application log."""
        return list(self.log)

    def enqueue_patch(self, patch_data: Dict):
        """User API: queue a new patch dict."""
        self._worker.enqueue(patch_data)

    def apply_patch_auto(self, patch_data: Dict, prefer_window: bool = True) -> Tuple[bool, str]:
        """Auto-select window-local or global fuzzy patch."""
        if prefer_window and 'start_line' in patch_data:
            # Line-based window mode
            return self.apply_patch_in_window(
                patch_data['original_snippet'],
                patch_data['modified_snippet'],
                start_line=patch_data['start_line'],
                radius=patch_data.get('radius', 20),
                replace_all=patch_data.get('replace_all', True),  # Default True for windows
                max_level=patch_data.get('max_level', 4),
                fuzzy_threshold=patch_data.get('fuzzy_threshold', 0.4)
            )
        elif prefer_window and 'start_loc' in patch_data and 'end_loc' in patch_data:
            # Character-based window mode
            return self.apply_patch_in_window(
                patch_data['original_snippet'],
                patch_data['modified_snippet'],
                radius=patch_data.get('radius', 20),
                replace_all=patch_data.get('replace_all', True),  # Default True for windows
                max_level=patch_data.get('max_level', 4),
                start_loc=patch_data['start_loc'],
                end_loc=patch_data['end_loc'],
                fuzzy_threshold=patch_data.get('fuzzy_threshold', 0.4)
            )
        else:
            # Global fuzzy mode
            return self.apply_patch_fuzzy(
                patch_data['original_snippet'],
                patch_data['modified_snippet'],
                replace_all=patch_data.get('replace_all', False),  # Default False for global
                max_level=patch_data.get('max_level', 4),
                fuzzy_threshold=patch_data.get('fuzzy_threshold', 0.4)
            )

    def _apply_patch_atomically(
        self,
        original: str,
        modified: str,
        target: str,
        replace_all: bool = True,
        max_level: int = 4,
        fuzzy_threshold: float = 0.4
    ) -> Tuple[str, List[bool], str]:
        """
        Apply a patch atomically using multiple fallback strategies.
        Args:
            original: Text to find and replace
            modified: Replacement text
            target: Text to search in
            replace_all: If True, replace all occurrences; if False, only first
            max_level: Strategy level limit (1=exact, 2=+whitespace, 3=+fuzzy, 4=+similarity)
            fuzzy_threshold: Match threshold for fuzzy matching (0.0-1.0, higher = stricter)
        Returns: (new_text, success_list, debug_info)
        """
        import re
        
        def _format_success(count: int, method: str, extra: str = "", positions: list = None) -> str:
            """Helper to format success messages consistently"""
            orig_short = original[:50] + ("..." if len(original) > 50 else "")
            mod_short = modified[:50] + ("..." if len(modified) > 50 else "")
            count_str = f"{count} {method}" if count != 1 else f"1 {method}"
            
            pos_info = ""
            if positions and len(positions) > 1:
                # For multiple positions, show them as a list
                pos_str = ", ".join(str(p) for p in positions[:10])  # Limit to first 10 positions
                if len(positions) > 10:
                    pos_str += f", +{len(positions) - 10} more"
                pos_info = f" at positions [{pos_str}]"
            elif positions and len(positions) == 1:
                pos_info = f" at pos {positions[0]}"
                
            return f"Replaced \"{orig_short}\" -> \"{mod_short}\" {count_str}{pos_info}{extra}"
        
        # STRATEGY 1: Exact string matching (fastest, most reliable)
        if replace_all:
            # Replace all occurrences - ideal for windowed patches
            if original in target:
                # Collect all positions before replacing
                positions = []
                start = 0
                while True:
                    pos = target.find(original, start)
                    if pos == -1:
                        break
                    positions.append(pos)
                    start = pos + 1
                
                new_text = target.replace(original, modified)
                count = len(positions)
                return new_text, [True], _format_success(count, "exact matches", positions=positions)
        else:
            # Replace only first occurrence
            pos = target.find(original)
            if pos >= 0:
                new_text = target[:pos] + modified + target[pos + len(original):]
                return new_text, [True], _format_success(1, "match", positions=[pos])
        
        # STRATEGY 2: Whitespace-normalized matching (level 2+)
        # Handle cases where whitespace differences prevent exact matching
        if max_level >= 2:
            normalized_original = re.sub(r'\s+', ' ', original.strip())
            if normalized_original and len(normalized_original) > 0:
                # Create a regex pattern that matches words with flexible whitespace
                pattern = r'\s*'.join(re.escape(word) for word in normalized_original.split())
                
                if replace_all:
                    # Replace all whitespace-normalized matches
                    matches = list(re.finditer(pattern, target))
                    if matches:
                        # Collect positions before replacing
                        positions = [match.start() for match in matches]
                        # Replace from end to beginning to maintain positions
                        new_text = target
                        for match in reversed(matches):
                            new_text = new_text[:match.start()] + modified + new_text[match.end():]
                        return new_text, [True], _format_success(len(matches), "whitespace-normalized matches", positions=positions)
                else:
                    # Replace only first whitespace-normalized match
                    match = re.search(pattern, target)
                    if match:
                        new_text = target[:match.start()] + modified + target[match.end():]
                        return new_text, [True], _format_success(1, "whitespace-normalized match", positions=[match.start()])
        
        # STRATEGY 3: Fuzzy matching using diff_match_patch library (level 3+)
        # Handles small typos, character differences, and approximate matches
        if max_level >= 3:
            # Configure fuzzy matching thresholds for this operation
            old_match_threshold = self.dmp.Match_Threshold
            old_patch_delete_threshold = self.dmp.Patch_DeleteThreshold
            self.dmp.Match_Threshold = fuzzy_threshold
            self.dmp.Patch_DeleteThreshold = fuzzy_threshold
            
            try:
                # Use diff_match_patch as designed: create patch from pattern to replacement
                patch = self.dmp.patch_make(original, modified)
                patch_text = self.dmp.patch_toText(patch)
                new_text, results = self.dmp.patch_apply(patch, target)
            finally:
                # Restore original thresholds
                self.dmp.Match_Threshold = old_match_threshold
                self.dmp.Patch_DeleteThreshold = old_patch_delete_threshold
            
            # Check if the fuzzy matching succeeded
            if all(results):
                # For replace_all, we need to apply the patch repeatedly
                if replace_all:
                    # Keep applying until no more matches found
                    positions = []
                    current_text = target
                    
                    while True:
                        temp_new_text, temp_results = self.dmp.patch_apply(patch, current_text)
                        if not all(temp_results) or temp_new_text == current_text:
                            break
                        
                        # Find where the change was made for logging
                        match_pos = self.dmp.match_main(current_text, original, 0)
                        if match_pos >= 0:
                            positions.append(match_pos)
                        
                        current_text = temp_new_text
                    
                    if positions:
                        return current_text, [True], _format_success(len(positions), "fuzzy matches", positions=positions)
                    else:
                        return new_text, results, _format_success(1, "fuzzy match", f": {patch_text}")
                else:
                    # Single replacement
                    match_pos = self.dmp.match_main(target, original, 0)
                    return new_text, results, _format_success(1, "fuzzy match", f": {patch_text}", positions=[match_pos] if match_pos >= 0 else None)
        
        # STRATEGY 4: Contextual similarity matching (level 4+, last resort)  
        # Find the most similar substring in the target - only for single replacement
        if max_level >= 4 and not replace_all and len(original) > 10:  # Only for reasonably long strings
            best_match_pos = -1
            best_match_len = 0
            best_match_end = -1
            
            # Slide a window across the target text looking for best character-level match
            for i in range(len(target) - len(original) + 1):
                substring = target[i:i + len(original)]
                # Count how many characters match at corresponding positions
                matches = sum(1 for a, b in zip(original, substring) if a == b)
                # Keep track of the best similarity score found so far
                if matches > best_match_len and matches >= len(original) * 0.7:  # Require 70% similarity
                    best_match_len = matches
                    best_match_pos = i
                    
                    # Find the actual end boundary by looking for logical end points
                    end_pos = i + len(original)
                    
                    # For function signatures, we need to find the complete parentheses content
                    # Look backward to see if we're inside parentheses
                    paren_count = 0
                    inside_parens = False
                    
                    # Check if the match contains or is inside parentheses
                    for char in target[i:end_pos]:
                        if char == '(':
                            paren_count += 1
                            inside_parens = True
                        elif char == ')':
                            paren_count -= 1
                    
                    # If we have unmatched opening parens, extend to find closing parens
                    if inside_parens and paren_count > 0:
                        while end_pos < len(target) and paren_count > 0:
                            if target[end_pos] == '(':
                                paren_count += 1
                            elif target[end_pos] == ')':
                                paren_count -= 1
                            end_pos += 1
                    
                    # Also extend to include remaining identifier chars (letters, digits, underscore)
                    while end_pos < len(target) and (target[end_pos].isalnum() or target[end_pos] == '_'):
                        end_pos += 1
                    
                    # Include closing delimiter if we're at one
                    if end_pos < len(target) and target[end_pos] in ')]}':
                        end_pos += 1
                    best_match_end = end_pos
            
            # If we found a good enough match, use it
            if best_match_pos >= 0:
                # Use the extended boundary for replacement
                actual_length = best_match_end - best_match_pos
                new_text = target[:best_match_pos] + modified + target[best_match_end:]
                similarity = best_match_len / len(original)
                return new_text, [True], _format_success(1, "partial match", f" (similarity: {similarity:.2f}, replaced {actual_length} chars)", positions=[best_match_pos])
        
        # ALL STRATEGIES FAILED: Return original text unchanged
        return target, [False], f"No match found for '{original[:50]}...' (max_level={max_level})"

    def apply_patch_fuzzy(self, orig: str, mod: str, replace_all: bool = False, max_level: int = 4, fuzzy_threshold: float = 0.4) -> Tuple[bool, str]:
        """
        Apply a fuzzy patch on the entire text by generating a full-text diff,<
        replacing only the first occurrence of the snippet.
        """
        if not self._worker._pause.is_set():
            raise RuntimeError("Queue is not running")
        # Delegate to the atomic helper on the full document
        new_full, results, patch_text = self._apply_patch_atomically(orig, mod, self.current_text, replace_all=replace_all, max_level=max_level, fuzzy_threshold=fuzzy_threshold)
        success = all(results)
        timestamp = time.time()
        self.log.append({
            'timestamp': timestamp,
            'mode': 'fuzzy-global',
            'success': success,
            'patch_text': patch_text
        })
        if success:
            self.current_text = new_full
        return success, self.current_text


    def apply_patch_in_window(self, orig: str, mod: str, start_line: int = None, radius: int = 20, replace_all: bool = True, max_level: int = 4, start_loc: int = None, end_loc: int = None, fuzzy_threshold: float = 0.4) -> Tuple[bool, str]:
        """
        Apply patch within a window. Supports both:
        - Line-based: start_line + radius  
        - Character-based: start_loc + end_loc + radius
        """ 
        if not self._worker._pause.is_set():
            raise RuntimeError("Queue is not running")
        
        # Determine window extraction mode
        if start_loc is not None and end_loc is not None:
            # CHARACTER-BASED window mode
            window_start = max(0, start_loc - radius)  
            window_end = min(len(self.current_text), end_loc + radius)
            window = self.current_text[window_start:window_end]
            mode = 'char-window'
            range_info = {'char_range': (window_start, window_end), 'target_range': (start_loc, end_loc)}
        else:
            # LINE-BASED window mode
            if start_line is None:
                raise ValueError("Either start_line or (start_loc + end_loc) must be provided")
            lines = self.current_text.splitlines()
            begin = max(0, start_line - radius)
            end = min(len(lines), start_line + radius + 1) 
            window = "\n".join(lines[begin:end])
            mode = 'line-window'
            range_info = {'line_range': (begin, end)}

        # Apply patch to extracted window
        new_window, results, patch_text = self._apply_patch_atomically(orig, mod, window, replace_all=replace_all, max_level=max_level, fuzzy_threshold=fuzzy_threshold)
        success = all(results)

        # Log outcome with appropriate mode
        timestamp = time.time()
        log_entry = {
            'timestamp': timestamp,
            'mode': mode,
            'success': success,
            'patch_text': patch_text
        }
        log_entry.update(range_info)
        self.log.append(log_entry)

        # Splice patched window back if successful
        if success:
            if mode == 'char-window':
                self.current_text = self.current_text[:window_start] + new_window + self.current_text[window_end:]
            else:
                patched_lines = new_window.splitlines()
                lines[begin:end] = patched_lines
                self.current_text = "\n".join(lines)
            
        return success, self.current_text
