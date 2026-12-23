"""
Verified built-in curriculum and diagnostic question bank for SmartLearn AI.
Covers all 12 built-in subjects with MCQ, conceptual, and coding questions across
easy, medium, and hard difficulties.
"""

def mcq(difficulty, prompt, options, correct_answer, explanation, hints=None):
    return {
        "question_type": "mcq",
        "difficulty": difficulty,
        "prompt": prompt,
        "code_starter": "",
        "options": options,
        "correct_answer": correct_answer,
        "rubric_keywords": [],
        "expected_output": "",
        "explanation": explanation,
        "hints": hints or ["Eliminate options that violate the core definition.", "Trace a small example step by step."],
    }


def conceptual(difficulty, prompt, correct_answer, rubric_keywords, explanation, hints=None):
    return {
        "question_type": "conceptual",
        "difficulty": difficulty,
        "prompt": prompt,
        "code_starter": "",
        "options": [],
        "correct_answer": correct_answer,
        "rubric_keywords": rubric_keywords,
        "expected_output": "",
        "explanation": explanation,
        "hints": hints or ["State the core definition clearly.", "Include one concrete use case or trade-off."],
    }


def coding(difficulty, prompt, code_starter, correct_answer, rubric_keywords, expected_output, explanation, hints=None):
    return {
        "question_type": "coding",
        "difficulty": difficulty,
        "prompt": prompt,
        "code_starter": code_starter,
        "options": [],
        "correct_answer": correct_answer,
        "rubric_keywords": rubric_keywords,
        "expected_output": expected_output,
        "explanation": explanation,
        "hints": hints or ["Check edge cases before writing the main logic.", "Keep variable names clear and return the required value."],
    }


SUBJECTS_CURRICULUM = [
    {
        "slug": "python",
        "name": "Python",
        "category": "Programming Languages",
        "description": "Core Python fundamentals, control flow, functions, collections, and object-oriented programming.",
        "knowledge_level": "Beginner",
        "topics": [
            {
                "name": "Python Basics",
                "description": "Syntax, indentation, comments, input/output, and program execution flow.",
                "explanation": "Python uses clean, readable syntax where indentation defines code blocks instead of curly braces. Programs run top-to-bottom through the Python interpreter, using `print()` for output and `input()` to read user text.",
                "key_concepts": [
                    "Indentation defines scope and code blocks",
                    "Interpreted execution line by line",
                    "Single-line comments with # and docstrings with triple quotes",
                    "input() always returns a string (str)"
                ],
                "examples": [
                    {"title": "Basic I/O and comment", "code": "# Greet the learner\nname = input('Enter name: ')\nprint(f'Hello, {name}!')"}
                ],
                "questions": [
                    mcq("easy", "How does Python define blocks of code (such as the body of an if statement or function)?", ["Curly braces { }", "Indentation (whitespace)", "begin / end keywords", "Semicolons ;"], "Indentation (whitespace)", "Python enforces indentation (commonly 4 spaces) to group statements into code blocks, making nesting explicit and readable.", ["Think about what follows the colon ':' in Python."]),
                    mcq("easy", "What data type does the built-in `input()` function always return in Python 3?", ["int", "str", "float", "bool"], "str", "`input()` always returns a string (`str`), even if the user types digits like `42`. You must convert it explicitly using `int()` or `float()` for arithmetic.", ["Try running type(input()) mentally when entering 10."]),
                    mcq("medium", "What is the output of `print('AI', 'Lab', sep='-', end='!')`?", ["AI Lab!", "AI-Lab!", "AI-Lab\\n!", "AI, Lab!"], "AI-Lab!", "The `sep` parameter sets the separator between printed arguments (`'-'`), and `end` replaces the default newline (`'!'`).", ["sep goes between arguments; end goes after the last argument."]),
                    conceptual("medium", "Why does Python raise an `IndentationError` and why is consistent indentation important?", "Python relies on indentation to denote block structure rather than braces. Inconsistent spaces or mixing tabs and spaces makes block boundaries ambiguous, so the parser halts with IndentationError.", ["indentation", "block", "scope", "whitespace", "tabs", "spaces"], "Consistent 4-space indentation lets Python determine which statements belong inside loops, conditionals, and functions.", ["Mention both syntax structure and readability."]),
                    coding("easy", "Write a single Python statement that reads nothing and prints `SmartLearn AI` followed by `Ready` separated by ` | `.", "print(...)", "print('SmartLearn AI', 'Ready', sep=' | ')", ["print", "sep"], "SmartLearn AI | Ready", "Passing both strings to `print()` with `sep=' | '` joins them cleanly without manual string concatenation.", ["Use the sep parameter of print()."]),
                ],
            },
            {
                "name": "Variables and Data Types",
                "description": "Dynamic typing, numeric/string/boolean types, type conversion, and mutability.",
                "explanation": "Python variables bind names to objects in memory without declaring static types. Core scalar types include `int`, `float`, `bool`, and `str`, while `None` represents the absence of a value. Understanding mutability (e.g., `list` is mutable, `str`/`tuple` are immutable) prevents subtle bugs.",
                "key_concepts": [
                    "Dynamic typing: types belong to objects, not variable names",
                    "int, float, bool, str, NoneType primitives",
                    "Explicit casting with int(), float(), str(), bool()",
                    "is checks object identity while == checks value equality"
                ],
                "examples": [
                    {"title": "Type checking and casting", "code": "score_text = '92'\nscore = int(score_text)\nprint(score + 8, type(score))"}
                ],
                "questions": [
                    mcq("easy", "Which of the following is an immutable built-in type in Python?", ["list", "dict", "str", "set"], "str", "Strings (`str`) cannot be modified in place after creation; string operations return new string objects.", ["Lists, dicts, and sets allow in-place element changes."]),
                    mcq("easy", "What is the result of `type(3 / 2)` in Python 3?", ["<class 'int'>", "<class 'float'>", "<class 'str'>", "<class 'double'>"], "<class 'float'>", "True division `/` always produces a `float` in Python 3 (`1.5`). Use `//` for floor division.", ["Contrast / with // in Python 3."]),
                    mcq("medium", "What does `bool('False')` evaluate to in Python?", ["False", "True", "None", "Raises ValueError"], "True", "Any non-empty string is truthy in Python, regardless of its characters. Only the empty string `''` is falsy.", ["Check whether the string is empty or non-empty."]),
                    mcq("hard", "Which statement accurately describes the difference between `==` and `is`?", ["Both compare memory addresses", "== compares values, while is compares object identity", "is compares values, while == compares types", "They are completely interchangeable"], "== compares values, while is compares object identity", "`==` invokes equality comparison (`__eq__`), whereas `is` checks whether both references point to the exact same object in memory (`id(a) == id(b)`).", ["Use `is` primarily with `None`."]),
                    conceptual("medium", "Explain what dynamic typing means in Python with a quick example.", "Dynamic typing means variable names are not locked to a single type; types are checked at runtime on the object referenced. For example, `x = 10` can later be reassigned to `x = 'ten'`.", ["runtime", "type", "object", "reassign", "variable"], "Because types attach to objects rather than variable declarations, Python checks type compatibility when operations execute.", ["Think about reassigning an int variable to a string."]),
                ],
            },
            {
                "name": "Conditional Statements",
                "description": "Branching logic using if, elif, else, boolean operators, and ternary expressions.",
                "explanation": "Conditionals steer program execution based on boolean expressions. Python evaluates `if`, `elif`, and `else` branches top-to-bottom and executes only the first truthy branch. Short-circuit evaluation with `and` / `or` skips unnecessary checks.",
                "key_concepts": [
                    "if / elif / else executes the first matching condition",
                    "Short-circuit evaluation with and, or, not",
                    "Chained comparisons like 0 <= score <= 100",
                    "Conditional (ternary) expression: a if cond else b"
                ],
                "examples": [
                    {"title": "Grade classification", "code": "if score >= 85:\n    grade = 'A'\nelif score >= 70:\n    grade = 'B'\nelse:\n    grade = 'C'"}
                ],
                "questions": [
                    mcq("easy", "How many branches of a single `if / elif / else` chain can execute for a given evaluation?", ["All true branches", "At most one branch", "At least two branches", "Only the else branch"], "At most one branch", "Python exits the `if/elif/else` chain as soon as the first truthy condition matches.", ["Compare multiple `if` statements vs `if/elif`."]),
                    mcq("medium", "What is the value of `0 or 'fallback' and 'final'` in Python?", ["0", "'fallback'", "'final'", "True"], "'final'", "`and` has higher precedence than `or`. `'fallback' and 'final'` evaluates to `'final'`, and `0 or 'final'` evaluates to `'final'`.", ["Remember operator precedence: not > and > or."]),
                    mcq("medium", "Which Python expression cleanly checks if `x` is between 10 and 20 inclusive?", ["10 <= x <= 20", "10 => x <= 20", "x in (10, 20)", "10 < x or x < 20"], "10 <= x <= 20", "Python supports chained comparisons, evaluating `10 <= x <= 20` as `10 <= x and x <= 20`.", ["Python lets you chain comparison operators directly."]),
                    coding("easy", "Write a function `check_status(score)` that returns `'Pass'` if `score >= 50` else `'Review'`.", "def check_status(score):\n    # Your code here\n    pass", "def check_status(score):\n    return 'Pass' if score >= 50 else 'Review'", ["if", "else", "return", "Pass", "Review", "50"], "Pass", "An `if/else` block or conditional expression checks `score >= 50` and returns the corresponding status string.", ["Use a simple if/else or ternary return."]),
                ],
            },
            {
                "name": "Loops",
                "description": "Iteration with for/while loops, range(), break, continue, else clauses, and comprehensions.",
                "explanation": "Loops repeat blocks of code efficiently. Use `for` when iterating over a sequence or known range, and `while` when repeating until a condition changes. `break` exits a loop immediately, while `continue` skips to the next iteration.",
                "key_concepts": [
                    "range(start, stop, step) excludes stop",
                    "break terminates loop; continue skips current iteration",
                    "for...else runs else only if loop did NOT hit break",
                    "enumerate() pairs index with value cleanly"
                ],
                "examples": [
                    {"title": "Iterating with enumerate", "code": "for idx, topic in enumerate(['Loops', 'Functions'], start=1):\n    print(idx, topic)"}
                ],
                "questions": [
                    mcq("easy", "Which numbers are produced by `list(range(2, 8, 2))`?", ["[2, 4, 6, 8]", "[2, 4, 6]", "[0, 2, 4, 6]", "[2, 3, 4, 5, 6, 7]"], "[2, 4, 6]", "`range(start, stop, step)` starts at 2, steps by 2, and stops strictly before 8.", ["The stop bound in range() is exclusive."]),
                    mcq("medium", "In a `for ... else:` loop, when does the `else` block execute?", ["Whenever the loop runs at least once", "Only when the loop finishes normally without hitting `break`", "Only when the loop hits `break`", "Never — it is a syntax error"], "Only when the loop finishes normally without hitting `break`", "Python's loop `else` clause runs strictly if the loop completes without being terminated by a `break` statement.", ["Think of it as 'no-break' clause."]),
                    mcq("medium", "What is the purpose of the `continue` keyword inside a loop?", ["Exits the entire loop", "Skips the rest of the current iteration and moves to the next", "Restarts the program", "Pauses execution until input"], "Skips the rest of the current iteration and moves to the next", "`continue` jumps straight to the next iteration check without executing remaining statements in the loop body.", ["Contrast continue with break."]),
                    coding("medium", "Write a function `sum_even(n)` that returns the sum of all even integers from `0` to `n` inclusive.", "def sum_even(n):\n    # Your code here\n    pass", "def sum_even(n):\n    return sum(i for i in range(0, n + 1, 2))", ["range", "for", "sum", "return", "2"], "12 (for n=6)", "Iterate with step 2 up to `n + 1` or check `i % 2 == 0`, accumulating into a total and returning it.", ["Remember range() stops before its end value, so use n + 1."]),
                    conceptual("hard", "When would you prefer a `while` loop over a `for` loop in Python?", "Use a `while` loop when the number of iterations is not known in advance and depends on a dynamic condition (such as retrying input until valid or running until convergence). Use `for` when iterating over a finite iterable.", ["condition", "unknown", "iterable", "convergence", "break", "finite"], "Choosing `for` for known iterables avoids accidental infinite loops and produces cleaner code.", ["Focus on whether iteration count is known beforehand."]),
                ],
            },
            {
                "name": "Functions",
                "description": "Function definitions, parameters, default arguments, *args/**kwargs, return values, scope, and closures.",
                "explanation": "Functions package reusable logic behind a clear name and interface. Understanding positional vs keyword arguments, mutable default argument pitfalls, LEGB variable scope, and explicit `return` values is essential before advancing to modular programs and OOP.",
                "key_concepts": [
                    "Functions without an explicit return statement return None",
                    "Never use mutable defaults like def f(items=[]); use None instead",
                    "*args collects extra positional arguments as a tuple; **kwargs collects keyword arguments as a dict",
                    "LEGB scope lookup: Local -> Enclosing -> Global -> Built-in"
                ],
                "examples": [
                    {"title": "Safe default argument pattern", "code": "def add_item(item, bucket=None):\n    if bucket is None:\n        bucket = []\n    bucket.append(item)\n    return bucket"}
                ],
                "questions": [
                    mcq("easy", "What does a Python function return if it has no `return` statement?", ["0", "False", "None", "Raises an error"], "None", "When execution reaches the end of a function without executing a `return` expression, Python implicitly returns `None`.", ["Think about calling print() and storing its return value."]),
                    mcq("easy", "Which keyword is used to define a standard named function in Python?", ["func", "def", "function", "lambda"], "def", "Use `def function_name(params):` to define a named function (`lambda` creates an anonymous single-expression function).", ["It is a 3-letter keyword."]),
                    mcq("medium", "What is the risk of writing `def append_tag(tag, tags=[]):` in Python?", ["SyntaxError at import time", "The default list is shared across all calls that omit `tags`", "Lists cannot be passed to functions", "It always returns None"], "The default list is shared across all calls that omit `tags`", "Default argument expressions are evaluated **once** at function definition time. Mutating a default list persists across future calls; use `tags=None` and create a fresh list inside the function.", ["When does Python evaluate default parameter values?"]),
                    mcq("medium", "Inside a function definition `def report(*args, **kwargs):`, what types are `args` and `kwargs`?", ["list and dict", "tuple and dict", "dict and tuple", "set and list"], "tuple and dict", "`*args` packs extra positional arguments into a `tuple`, while `**kwargs` packs extra keyword arguments into a `dict`.", ["Positional arguments preserve order in an immutable sequence."]),
                    mcq("hard", "In what order does Python resolve variable names inside nested functions (the scope resolution rule)?", ["Global -> Local -> Enclosing -> Built-in", "Local -> Enclosing -> Global -> Built-in", "Built-in -> Local -> Global -> Enclosing", "Local -> Global -> Built-in -> Enclosing"], "Local -> Enclosing -> Global -> Built-in", "Python follows the **LEGB** rule: Local scope first, then Enclosing function scopes, then module Global scope, and finally Built-in names.", ["Remember the acronym LEGB."]),
                    conceptual("medium", "Explain the difference between a function parameter and an argument, and why returning a value is usually better than printing inside a function.", "A parameter is the variable name in the function definition; an argument is the actual value passed when calling it. Returning values makes functions reusable, testable, and composable in expressions, whereas printing only produces console output and returns None.", ["parameter", "argument", "return", "reusable", "testable", "print"], "Returning values separates computation from presentation so callers can store, test, or chain results.", ["Define both terms and compare print vs return."]),
                    coding("medium", "Write a function `average_scores(scores, default=0)` that returns the arithmetic mean of `scores`, or `default` if the list is empty.", "def average_scores(scores, default=0):\n    # Your code here\n    pass", "def average_scores(scores, default=0):\n    if not scores:\n        return default\n    return sum(scores) / len(scores)", ["def", "if", "sum", "len", "return", "default"], "80.0 (for [70, 90])", "Guard against division by zero when `scores` is empty, then divide `sum(scores)` by `len(scores)`.", ["Check `if not scores:` before dividing by `len(scores)`."]),
                ],
            },
            {
                "name": "Lists and Tuples",
                "description": "Ordered collections, slicing, list methods, tuple unpacking, and mutability trade-offs.",
                "explanation": "Lists (`[]`) are mutable ordered sequences suited for collections that grow or change. Tuples (`()`) are immutable ordered sequences ideal for fixed records, multiple return values, and dictionary keys (when elements are hashable).",
                "key_concepts": [
                    "Slicing syntax: seq[start:stop:step] creates a shallow copy",
                    "List comprehensions build lists concisely and readably",
                    "Lists are mutable; tuples are immutable and can be dict keys if hashable",
                    "Beware shallow aliasing: b = a does NOT copy a list"
                ],
                "examples": [
                    {"title": "Tuple unpacking and slicing", "code": "nums = [10, 20, 30, 40]\nprint(nums[::-1])  # [40, 30, 20, 10]\nfirst, *rest = nums"}
                ],
                "questions": [
                    mcq("easy", "What does `items[::-1]` return for a list `items`?", ["Only the last element", "A new list in reverse order", "Raises IndexError", "Deletes the last element"], "A new list in reverse order", "A slice step of `-1` walks backward through the entire sequence, producing a reversed shallow copy.", ["Negative step reverses slice traversal."]),
                    mcq("medium", "Which expression creates a genuine shallow copy of a list `a` instead of an alias?", ["b = a", "b = a.copy()", "b = list(a[0])", "b = a.append()"], "b = a.copy()", "`b = a` only copies the reference so mutations affect both names. `a.copy()` or `a[:]` creates a new list object.", ["Check whether changing `b` would also change `a`."]),
                    mcq("hard", "Why can a tuple like `(1, 2)` be used as a dictionary key whereas a list `[1, 2]` cannot?", ["Tuples are always shorter", "Tuples of hashable elements are immutable and hashable", "Lists cannot contain integers", "Dictionaries only accept strings or tuples of length 2"], "Tuples of hashable elements are immutable and hashable", "Dictionary keys must be hashable (have a stable hash over their lifetime). Mutable lists cannot guarantee a stable hash.", ["Think about immutability and hash stability."]),
                    coding("medium", "Write a list comprehension expression that returns the squares of all odd numbers in `nums`.", "nums = [1, 2, 3, 4, 5]\nsquares = ...", "squares = [x * x for x in nums if x % 2 != 0]", ["for", "in", "if", "%", "*"], "[1, 9, 25]", "Filter with `if x % 2 != 0` inside `[x * x for x in nums ...]`.", ["Use `x % 2 != 0` as the filter condition."]),
                ],
            },
            {
                "name": "Object-Oriented Programming",
                "description": "Classes, objects, __init__, encapsulation, inheritance, polymorphism, and dunder methods.",
                "explanation": "OOP models domain entities by bundling state (attributes) and behavior (methods) into classes. Core pillars include encapsulation, inheritance, polymorphism, and abstraction. Python uses `self` explicitly to reference the current instance.",
                "key_concepts": [
                    "__init__ initializes a newly constructed instance",
                    "self refers to the instance calling the method",
                    "Inheritance reuses behavior; super() calls parent methods",
                    "Class attributes are shared; instance attributes live on self"
                ],
                "examples": [
                    {"title": "Simple Student class", "code": "class Student:\n    def __init__(self, name):\n        self.name = name\n    def greet(self):\n        return f'Hi, {self.name}'"}
                ],
                "questions": [
                    mcq("easy", "What is the primary purpose of the `__init__` method in a Python class?", ["Delete an object from memory", "Initialize a new object's instance attributes", "Define global variables", "Import parent modules"], "Initialize a new object's instance attributes", "`__init__` is automatically called when a class is instantiated so you can set initial state on `self`.", ["Think about what runs when you call Student('Rahul')."]),
                    mcq("medium", "What is the difference between a class attribute and an instance attribute?", ["Class attributes are shared across all instances; instance attributes are unique to each object", "Instance attributes cannot be strings", "Class attributes require super()", "There is no difference"], "Class attributes are shared across all instances; instance attributes are unique to each object", "Attributes defined directly inside the class body belong to the class and are shared; attributes assigned to `self.attr` belong to that individual instance.", ["Where is the attribute assigned: class body vs self?"]),
                    mcq("hard", "Why should a subclass call `super().__init__(...)` when overriding `__init__`?", ["To delete parent methods", "To ensure the parent class initializes its own required attributes", "To convert the class into a tuple", "Python requires it syntactically"], "To ensure the parent class initializes its own required attributes", "Overriding `__init__` replaces the parent initializer; calling `super().__init__()` preserves parent state setup cleanly and respects cooperative multiple inheritance (MRO).", ["Think about inherited attributes used by parent methods."]),
                    conceptual("medium", "Briefly explain polymorphism in Python with a practical example.", "Polymorphism lets different classes expose the same method name with distinct behaviors, so callers can invoke `obj.process()` without checking the concrete type (duck typing or inheritance overriding).", ["same", "method", "interface", "different", "behavior", "override", "duck"], "Duck typing in Python naturally supports polymorphism whenever objects implement the expected methods.", ["Mention calling one method name on multiple object types."]),
                ],
            },
        ],
    },
    {
        "slug": "data-structures",
        "name": "Data Structures",
        "category": "Computer Science Core",
        "description": "Arrays, linked lists, stacks, queues, trees, hash tables, graphs, and complexity analysis.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "Arrays and Big-O Complexity",
                "description": "Contiguous memory, indexing, amortized resizing, and asymptotic time/space bounds.",
                "explanation": "Arrays store elements contiguously, giving O(1) random access by index but O(n) insertion/deletion in the middle because elements must shift. Big-O notation characterizes worst-case growth rate as input size n scales.",
                "key_concepts": ["O(1) random access by index", "O(n) linear scan and mid-array insertion", "Dynamic array amortized O(1) append", "Space vs time complexity trade-offs"],
                "examples": [{"title": "Constant vs linear access", "code": "first = arr[0]        # O(1)\nfound = target in arr # O(n)"}],
                "questions": [
                    mcq("easy", "What is the time complexity of accessing an element by index in an array?", ["O(1)", "O(log n)", "O(n)", "O(n log n)"], "O(1)", "Contiguous memory lets the address be computed directly as `base + index * element_size`.", ["Does array length affect index arithmetic?"]),
                    mcq("medium", "What is the time complexity of inserting an element at index 0 of a dynamic array of length n?", ["O(1)", "O(log n)", "O(n)", "O(n^2)"], "O(n)", "All n existing elements must shift one position right to make space at index 0.", ["How many elements move when inserting at the front?"]),
                    mcq("medium", "Why is appending to the end of a dynamic array considered amortized O(1)?", ["It never resizes", "Capacity doubles periodically so expensive O(n) copies happen rarely", "It uses a linked list internally", "Python hides the loop"], "Capacity doubles periodically so expensive O(n) copies happen rarely", "Geometric growth spreads the O(n) reallocation cost across O(n) cheap appends, averaging O(1) per append.", ["Think about doubling capacity instead of growing by +1."]),
                ],
            },
            {
                "name": "Stacks and Queues",
                "description": "LIFO vs FIFO abstractions, call stacks, BFS/DFS usage, and implementations.",
                "explanation": "A Stack follows LIFO (Last In, First Out) — ideal for undo history, recursion call stacks, and bracket matching. A Queue follows FIFO (First In, First Out) — ideal for task scheduling and Breadth-First Search.",
                "key_concepts": ["Stack: push/pop at top (LIFO)", "Queue: enqueue at rear, dequeue at front (FIFO)", "Circular queues avoid O(n) shifting", "collections.deque gives O(1) operations on both ends"],
                "examples": [{"title": "Using deque as queue", "code": "from collections import deque\nq = deque()\nq.append('task1')\nnext_task = q.popleft()"}],
                "questions": [
                    mcq("easy", "Which ordering principle does a Stack follow?", ["FIFO", "LIFO", "Priority-based", "Random access"], "LIFO", "A stack always removes the most recently added item (Last In, First Out).", ["Think of a stack of plates."]),
                    mcq("medium", "Which data structure is best suited for validating balanced parentheses `({[]})`?", ["Queue", "Stack", "Binary Heap", "Hash Set"], "Stack", "Push opening brackets and pop on each closing bracket; the top must match the closing pair.", ["Which opening bracket must match first?"]),
                    conceptual("medium", "Compare how a Stack and a Queue are used in graph traversal algorithms.", "DFS uses a Stack (explicit or recursion call stack) to explore as deep as possible first, while BFS uses a Queue to explore neighbors level by level and find shortest unweighted paths.", ["dfs", "bfs", "stack", "queue", "level", "depth", "lifo", "fifo"], "Traversal order directly mirrors LIFO (depth-first) vs FIFO (breadth-first).", ["Connect LIFO to DFS and FIFO to BFS."]),
                ],
            },
            {
                "name": "Linked Lists and Hash Tables",
                "description": "Node pointers, singly/doubly linked lists, hash functions, and collision resolution.",
                "explanation": "Linked lists connect nodes via pointers for O(1) head insertion without shifting, but sacrifice O(1) random indexing. Hash tables map keys via a hash function to array buckets for average O(1) lookup, handling collisions via chaining or open addressing.",
                "key_concepts": ["Singly linked list stores data + next pointer", "Hash collisions solved by chaining or open addressing", "Load factor affects hash table performance", "Worst-case hash lookup is O(n) if all keys collide"],
                "examples": [{"title": "Dictionary lookup", "code": "counts = {'loops': 4, 'functions': 2}\nprint(counts.get('functions', 0)) # avg O(1)"}],
                "questions": [
                    mcq("easy", "What is the average-case lookup time complexity in a well-sized Hash Table?", ["O(1)", "O(log n)", "O(n)", "O(n^2)"], "O(1)", "With a good hash function and low load factor, computing the bucket index takes constant time.", ["Direct bucket indexing avoids scanning all keys."]),
                    mcq("medium", "Which operation is slower on a singly linked list than on an array?", ["Inserting at the head", "Accessing the k-th element by index", "Deleting the head node", "Creating a single new node"], "Accessing the k-th element by index", "Linked lists lack contiguous memory, requiring O(k) pointer traversal from the head.", ["Can you jump directly to index k without pointers?"]),
                ],
            },
            {
                "name": "Trees and Graphs",
                "description": "Binary Search Trees, tree traversals (inorder/preorder/postorder), heaps, and graph representations.",
                "explanation": "Trees are acyclic hierarchical structures. In a Binary Search Tree (BST), left descendants are smaller and right descendants are larger, enabling O(log n) search when balanced. Graphs generalize trees with arbitrary edges and possible cycles.",
                "key_concepts": ["BST inorder traversal visits keys in sorted order", "Balanced BST height is O(log n); skewed BST degrades to O(n)", "Adjacency list is space-efficient for sparse graphs", "Heap supports O(log n) insert and O(1) peek min/max"],
                "examples": [{"title": "Inorder traversal", "code": "def inorder(node):\n    if node:\n        inorder(node.left)\n        print(node.val)\n        inorder(node.right)"}],
                "questions": [
                    mcq("easy", "Which traversal of a Binary Search Tree produces values in ascending sorted order?", ["Preorder", "Inorder", "Postorder", "Level-order"], "Inorder", "Visiting Left -> Root -> Right guarantees every smaller value prints before the root and larger values after.", ["Left is smaller, then root, then right."]),
                    mcq("hard", "When is an adjacency list preferred over an adjacency matrix for storing a graph?", ["When the graph is very dense", "When the graph is sparse (far fewer edges than V^2)", "When checking edge existence must always be O(1)", "When V < 3"], "When the graph is sparse (far fewer edges than V^2)", "An adjacency list uses O(V + E) memory instead of O(V^2), saving substantial space on sparse graphs.", ["Compare O(V+E) vs O(V^2)."]),
                ],
            },
        ],
    },
    {
        "slug": "dbms",
        "name": "DBMS",
        "category": "Computer Science Core",
        "description": "Relational databases, SQL queries, normalization, indexing, and ACID transactions.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "Relational Model and SQL Basics",
                "description": "Tables, primary/foreign keys, SELECT, WHERE, JOINs, GROUP BY, and HAVING.",
                "explanation": "Relational databases organize data into tables (relations) linked via primary and foreign keys. SQL retrieves and aggregates data declaratively using SELECT, WHERE (row filter), GROUP BY, and HAVING (group filter).",
                "key_concepts": ["Primary key uniquely identifies each row and cannot be NULL", "Foreign key enforces referential integrity", "WHERE filters rows before grouping; HAVING filters groups after", "INNER JOIN returns matching rows; LEFT JOIN keeps all left rows"],
                "examples": [{"title": "Grouping with HAVING", "code": "SELECT topic, AVG(score) AS avg_s\nFROM attempts\nGROUP BY topic\nHAVING AVG(score) < 60;"}],
                "questions": [
                    mcq("easy", "Which SQL clause filters aggregated groups AFTER `GROUP BY` has been applied?", ["WHERE", "HAVING", "ORDER BY", "DISTINCT"], "HAVING", "`WHERE` filters individual rows before grouping, whereas `HAVING` filters grouped rows based on aggregate conditions.", ["WHERE cannot directly use aggregates like AVG()."]),
                    mcq("medium", "What is the key difference between `INNER JOIN` and `LEFT JOIN`?", ["INNER JOIN sorts results", "LEFT JOIN preserves unmatched rows from the left table with NULLs on the right", "LEFT JOIN deletes right-table rows", "No difference exists"], "LEFT JOIN preserves unmatched rows from the left table with NULLs on the right", "An INNER JOIN drops unmatched rows on both sides, while LEFT JOIN keeps every left row.", ["Think about a student with zero attempts yet."]),
                ],
            },
            {
                "name": "Normalization and Keys",
                "description": "Functional dependencies, 1NF, 2NF, 3NF, BCNF, and reducing update anomalies.",
                "explanation": "Normalization systematically decomposes tables to eliminate redundancy and insertion/update/deletion anomalies. 1NF requires atomic values; 2NF removes partial dependencies; 3NF removes transitive dependencies.",
                "key_concepts": ["1NF: atomic values, no repeating groups", "2NF: no partial dependency on part of a composite key", "3NF: no transitive dependency of non-key on non-key attribute", "Avoids update, insert, and delete anomalies"],
                "examples": [{"title": "3NF split", "code": "Students(student_id, name, dept_id)\nDepartments(dept_id, dept_name)"}],
                "questions": [
                    mcq("medium", "Which normal form specifically eliminates transitive dependencies among non-key attributes?", ["1NF", "2NF", "3NF", "UNF"], "3NF", "Third Normal Form ensures every non-key attribute depends only on candidate keys, never on another non-key attribute.", ["Remember: the key, the whole key (2NF), and nothing but the key (3NF)."]),
                    conceptual("medium", "Why do we normalize relational database tables instead of storing everything in one giant table?", "Normalization eliminates duplicate data and prevents update, insert, and delete anomalies so each fact lives in one authoritative place, improving integrity and consistency.", ["redundancy", "anomaly", "update", "insert", "delete", "integrity", "consistency"], "Normalized schemas protect consistency while joins reconstruct combined views on demand.", ["Mention update/insert/delete anomalies."]),
                ],
            },
            {
                "name": "Transactions and ACID Properties",
                "description": "Atomicity, Consistency, Isolation, Durability, locking, and indexes.",
                "explanation": "Transactions group multiple SQL operations into one reliable logical unit. ACID guarantees keep databases trustworthy even during crashes or concurrent writes.",
                "key_concepts": ["Atomicity: all or nothing (commit/rollback)", "Consistency: preserves schema constraints and invariants", "Isolation: concurrent transactions do not corrupt each other", "Durability: committed changes survive crashes"],
                "examples": [{"title": "Bank transfer transaction", "code": "BEGIN;\nUPDATE accounts SET bal = bal - 500 WHERE id = 1;\nUPDATE accounts SET bal = bal + 500 WHERE id = 2;\nCOMMIT;"}],
                "questions": [
                    mcq("easy", "Which ACID property guarantees a bank transfer either completes BOTH debit and credit or performs NEITHER?", ["Atomicity", "Isolation", "Durability", "Scalability"], "Atomicity", "Atomicity makes a multi-step transaction indivisible: partial failures roll back completely.", ["All-or-nothing rule."]),
                    mcq("medium", "What is the main trade-off of adding many indexes to a heavily write-intensive table?", ["Reads become slower", "INSERT/UPDATE/DELETE become slower and storage increases", "Foreign keys stop working", "Data gets deleted"], "INSERT/UPDATE/DELETE become slower and storage increases", "Every index must be updated whenever rows change, trading extra write overhead and disk space for faster lookups.", ["Indexes accelerate SELECT queries at a write cost."]),
                ],
            },
        ],
    },
    {
        "slug": "javascript",
        "name": "JavaScript",
        "category": "Web & Scripting",
        "description": "Modern ES6+ syntax, closures, promises, async/await, event loop, and DOM concepts.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "Scope, Closures and ES6+",
                "description": "let/const/var, hoisting, arrow functions, destructuring, and lexical closures.",
                "explanation": "Modern JavaScript uses block-scoped `let` and `const` instead of function-scoped `var`. Closures allow an inner function to retain access to variables from its outer lexical scope even after the outer function finishes.",
                "key_concepts": ["let/const are block-scoped; var is function-scoped", "Arrow functions inherit lexical `this`", "Closures preserve outer variables after return", "Always prefer strict equality === over =="],
                "examples": [{"title": "Closure counter", "code": "function makeCounter() {\n  let n = 0;\n  return () => ++n;\n}"}],
                "questions": [
                    mcq("easy", "Which keyword declares a block-scoped variable that cannot be reassigned?", ["var", "let", "const", "static"], "const", "`const` prevents reassigning the binding (though properties of objects declared with const can still be mutated).", ["Compare let vs const."]),
                    mcq("medium", "What does `===` check in JavaScript that `==` does not?", ["Memory address", "Both value AND type without implicit coercion", "Only string length", "Prototype chain"], "Both value AND type without implicit coercion", "`'5' == 5` is `true` due to coercion, whereas `'5' === 5` is `false` because their types differ.", ["Think about `'5'` vs `5`."]),
                    conceptual("medium", "Explain what a closure is in JavaScript and give one practical use case.", "A closure is a function bundled with references to its surrounding lexical scope. It lets inner functions remember private state such as counters, memoization caches, or event callbacks.", ["lexical", "scope", "outer", "state", "private", "function"], "Closures are foundational for React hooks, callbacks, and data encapsulation.", ["Mention retaining outer variables after the outer function returns."]),
                ],
            },
            {
                "name": "Async JavaScript and Event Loop",
                "description": "Promises, async/await, microtasks vs macrotasks, and fetch error handling.",
                "explanation": "JavaScript executes on a single main thread using the event loop to manage asynchronous operations without blocking the UI. Promises and `async/await` make async chains readable and composable.",
                "key_concepts": ["Promise states: pending, fulfilled, rejected", "async/await wraps Promises in synchronous-looking code", "Microtasks (Promise.then) run before macrotasks (setTimeout)", "Always handle rejections with try/catch or .catch()"],
                "examples": [{"title": "Async fetch with try/catch", "code": "async function loadData(url) {\n  const res = await fetch(url);\n  if (!res.ok) throw new Error('Request failed');\n  return res.json();\n}"}],
                "questions": [
                    mcq("medium", "In what order will `console.log('A')`, `setTimeout(() => console.log('B'), 0)`, `Promise.resolve().then(() => console.log('C'))`, `console.log('D')` print?", ["A, B, C, D", "A, D, C, B", "A, D, B, C", "C, A, D, B"], "A, D, C, B", "Synchronous logs run first (A, D), then the microtask queue (Promise C), and finally the macrotask queue (setTimeout B).", ["Microtasks drain before macrotasks."]),
                    mcq("easy", "What are the three possible states of a JavaScript Promise?", ["open, closed, paused", "pending, fulfilled, rejected", "start, running, done", "resolved, failed, cancelled"], "pending, fulfilled, rejected", "A Promise begins `pending` and settles permanently as either `fulfilled` (resolved with a value) or `rejected` (failed with a reason).", ["A promise can only settle once."]),
                ],
            },
        ],
    },
    {
        "slug": "java",
        "name": "Java",
        "category": "Programming Languages",
        "description": "JVM architecture, strong typing, OOP, interfaces, exceptions, and Collections framework.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "Java Core and OOP",
                "description": "JVM/JRE/JDK, primitive vs reference types, classes, interfaces, and polymorphism.",
                "explanation": "Java compiles source code to platform-independent bytecode executed on the JVM. It enforces static typing and class-based OOP with single class inheritance and multiple interface implementation.",
                "key_concepts": ["JVM executes compiled .class bytecode", "Use .equals() for String content, == for reference identity", "Abstract classes can hold state; interfaces define contracts", "Collections: List, Set, Map"],
                "examples": [{"title": "String comparison", "code": "String a = new String(\"AI\");\nboolean same = a.equals(\"AI\"); // true"}],
                "questions": [
                    mcq("easy", "How should you compare the character content of two `String` objects in Java?", ["a == b", "a.equals(b)", "a === b", "a.compare(b)"], "a.equals(b)", "`==` compares object references in Java; `.equals()` compares the actual string contents.", ["Reference equality vs value equality."]),
                    mcq("medium", "Which statement correctly distinguishes an interface from an abstract class in Java?", ["A class can extend multiple abstract classes", "A class can implement multiple interfaces but extend only one class", "Interfaces cannot declare method signatures", "Abstract classes cannot have constructors"], "A class can implement multiple interfaces but extend only one class", "Java avoids diamond ambiguity by allowing single class inheritance while permitting multiple interface implementations.", ["Multiple inheritance in Java is done via interfaces."]),
                ],
            },
            {
                "name": "Collections and Exceptions",
                "description": "ArrayList, HashMap, checked vs unchecked exceptions, and try-with-resources.",
                "explanation": "Java's Collections Framework provides standard data structures like `ArrayList` and `HashMap`. Checked exceptions must be handled or declared, while unchecked (`RuntimeException`) represent programming bugs.",
                "key_concepts": ["Checked exceptions verified at compile time", "HashMap stores key-value pairs with avg O(1) lookup", "try-with-resources auto-closes AutoCloseable resources", "finally executes whether an exception occurred or not"],
                "examples": [{"title": "HashMap usage", "code": "Map<String, Integer> m = new HashMap<>();\nm.put(\"Python\", 90);"}],
                "questions": [
                    mcq("medium", "What is the difference between checked and unchecked exceptions in Java?", ["Checked exceptions are verified by the compiler to be caught or declared", "Unchecked exceptions cannot be caught", "Checked exceptions only happen in multithreading", "There is no difference"], "Checked exceptions are verified by the compiler to be caught or declared", "Subclasses of `Exception` (excluding `RuntimeException`) are checked at compile time to enforce explicit error handling.", ["Think about IOException vs NullPointerException."]),
                ],
            },
        ],
    },
    {
        "slug": "c-programming",
        "name": "C Programming",
        "category": "Programming Languages",
        "description": "Pointers, memory management, arrays, strings, structs, and compilation stages.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "Pointers and Memory",
                "description": "Addresses, dereferencing, stack vs heap, malloc/free, and dangling pointers.",
                "explanation": "C exposes direct memory access through pointers. Stack variables are managed automatically per function call, whereas heap allocations via `malloc()` must be explicitly released with `free()` to avoid memory leaks.",
                "key_concepts": ["& gets address; * dereferences pointer", "Always match malloc/calloc with free()", "Null-terminated strings end with '\\0'", "Buffer overflows occur when writing past allocated bounds"],
                "examples": [{"title": "Pointer basics", "code": "int x = 10;\nint *p = &x;\n*p = 25; // x is now 25"}],
                "questions": [
                    mcq("easy", "In C, which operator retrieves the memory address of a variable?", ["*", "&", "->", "%"], "&", "The address-of operator `&x` produces a pointer to `x`, while `*p` dereferences the pointer.", ["Think about scanf('%d', &x)."]),
                    mcq("medium", "What happens if a C program calls `malloc()` repeatedly without calling `free()`?", ["Automatic garbage collection cleans it up", "Memory leak — heap usage keeps growing until released or process exits", "Stack overflow immediately", "Compiler deletes malloc calls"], "Memory leak — heap usage keeps growing until released or process exits", "C has no garbage collector; heap blocks stay reserved until `free()` is called or the program terminates.", ["C requires manual memory management."]),
                ],
            },
        ],
    },
    {
        "slug": "cpp",
        "name": "C++",
        "category": "Programming Languages",
        "description": "OOP in C++, references, STL containers, smart pointers, and RAII.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "STL and Memory Safety",
                "description": "std::vector, std::map, references, RAII, and smart pointers.",
                "explanation": "Modern C++ combines high performance with safe resource management through RAII (Resource Acquisition Is Initialization), smart pointers (`std::unique_ptr`, `std::shared_ptr`), and standard STL containers.",
                "key_concepts": ["std::vector gives dynamic contiguous storage", "References cannot be null or rebound", "RAII ties resource cleanup to object destructor scope", "Prefer unique_ptr over raw new/delete"],
                "examples": [{"title": "Smart pointer", "code": "auto p = std::make_unique<int>(42);"}],
                "questions": [
                    mcq("medium", "What core principle does RAII enforce in C++?", ["Allocating all memory globally", "Acquiring resources in constructors and releasing them automatically in destructors", "Replacing classes with C structs", "Disabling exceptions"], "Acquiring resources in constructors and releasing them automatically in destructors", "RAII guarantees deterministic cleanup even when functions return early or throw exceptions.", ["Link resource lifetime to object scope."]),
                    mcq("easy", "Which STL container guarantees sorted unique keys in C++?", ["std::vector", "std::set", "std::queue", "std::unordered_map"], "std::set", "`std::set` is typically implemented as a balanced binary search tree keeping unique elements in sorted order.", ["Compare set vs unordered_set vs vector."]),
                ],
            },
        ],
    },
    {
        "slug": "web-development",
        "name": "Web Development",
        "category": "Web & Scripting",
        "description": "Semantic HTML5, responsive CSS Flexbox/Grid, HTTP/REST fundamentals, and accessibility.",
        "knowledge_level": "Beginner",
        "topics": [
            {
                "name": "HTML, CSS and Responsive Layout",
                "description": "Semantic tags, box model, Flexbox, CSS Grid, and mobile-first media queries.",
                "explanation": "Semantic HTML (`<main>`, `<nav>`, `<article>`) improves accessibility and SEO. CSS Flexbox excels at one-dimensional layouts while CSS Grid handles two-dimensional page structures cleanly.",
                "key_concepts": ["Box model: content + padding + border + margin", "box-sizing: border-box keeps declared widths predictable", "Flexbox for 1D alignment; Grid for 2D rows & columns", "Use HTTP status codes properly (200, 201, 400, 401, 404, 500)"],
                "examples": [{"title": "Responsive Grid", "code": ".grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 1rem; }"}],
                "questions": [
                    mcq("easy", "Which HTTP status code indicates that a requested resource was NOT found?", ["200", "301", "404", "500"], "404", "`404 Not Found` signals that the server could not locate the target resource.", ["4xx codes indicate client-side errors."]),
                    mcq("medium", "What is the main advantage of setting `box-sizing: border-box;`?", ["Removes all margins", "Includes padding and border inside an element's specified width and height", "Converts inline elements to flexbox", "Disables z-index"], "Includes padding and border inside an element's specified width and height", "With `border-box`, adding padding no longer unexpectedly expands a card beyond its declared width.", ["Think about layout math when adding padding."]),
                ],
            },
        ],
    },
    {
        "slug": "machine-learning",
        "name": "Machine Learning",
        "category": "AI & Data Science",
        "description": "Supervised vs unsupervised learning, overfitting, validation, metrics, and gradient descent.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "Model Evaluation and Generalization",
                "description": "Train/val/test splits, bias-variance tradeoff, overfitting, precision/recall, and F1.",
                "explanation": "A model's value depends on how well it generalizes to unseen data. Overfitting occurs when a model memorizes training noise, causing low training error but high test error. Evaluation metrics must match class balance.",
                "key_concepts": ["Overfitting = high variance; underfitting = high bias", "Always evaluate final performance on a held-out test set", "Precision vs Recall for imbalanced classification", "Regularization (L1/L2) penalizes excessive model complexity"],
                "examples": [{"title": "Checking train vs test gap", "code": "from sklearn.model_selection import train_test_split\nX_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2)"}],
                "questions": [
                    mcq("easy", "A model achieves 99% accuracy on training data but only 62% on validation data. What is this called?", ["Underfitting", "Overfitting", "Data augmentation", "Normalization"], "Overfitting", "Memorizing training patterns hurts generalization to unseen data — classic overfitting (high variance).", ["Compare training performance against unseen validation data."]),
                    mcq("medium", "Why is plain accuracy misleading on a dataset where 98% of cases are negative and 2% are positive?", ["Accuracy cannot be computed for binary data", "A dummy model predicting always negative still gets 98% accuracy while missing every positive case", "Accuracy requires regression labels", "Negative cases are ignored"], "A dummy model predicting always negative still gets 98% accuracy while missing every positive case", "Use precision, recall, F1-score, or PR-AUC on imbalanced datasets to measure minority-class detection.", ["Think about predicting 'negative' for every input."]),
                ],
            },
        ],
    },
    {
        "slug": "artificial-intelligence",
        "name": "Artificial Intelligence",
        "category": "AI & Data Science",
        "description": "Search algorithms, heuristics, knowledge representation, reasoning, and LLM/RAG fundamentals.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "Search and Retrieval-Augmented Systems",
                "description": "BFS, DFS, A* search, heuristics, embeddings, and RAG grounding principles.",
                "explanation": "Classical AI uses search algorithms like A* combining path cost g(n) with an admissible heuristic h(n). Modern AI apps use Retrieval-Augmented Generation (RAG) to ground LLM responses in verified source documents and reduce hallucinations.",
                "key_concepts": ["A* evaluates f(n) = g(n) + h(n)", "Admissible heuristic never overestimates true cost to goal", "RAG retrieves relevant chunks before generating answers", "Grounding reduces fabricated or unsupported claims"],
                "examples": [{"title": "A* priority score", "code": "f_score = g_cost_so_far + heuristic_to_goal"}],
                "questions": [
                    mcq("medium", "In A* search, what does the evaluation function `f(n) = g(n) + h(n)` represent?", ["Total memory used", "Actual cost from start to n plus estimated cost from n to goal", "Number of visited neighbors", "Depth of the tree squared"], "Actual cost from start to n plus estimated cost from n to goal", "A* balances known cost `g(n)` with heuristic estimate `h(n)` to find optimal paths efficiently when `h(n)` is admissible.", ["g is past cost; h is estimated future cost."]),
                    conceptual("medium", "Why do educational AI systems use RAG (Retrieval-Augmented Generation) instead of relying purely on LLM memory?", "RAG retrieves verified excerpts from uploaded textbooks or notes and conditions the response on them, improving factual accuracy, enabling citations, and preventing fabricated questions when source content is missing.", ["retrieval", "verified", "documents", "grounding", "hallucination", "citation", "context"], "Grounding keeps answers traceable to the learner's exact syllabus materials.", ["Focus on grounding, citations, and avoiding hallucinations."]),
                ],
            },
        ],
    },
    {
        "slug": "computer-networks",
        "name": "Computer Networks",
        "category": "Systems & Infrastructure",
        "description": "OSI/TCP-IP layers, HTTP/HTTPS, DNS, TCP vs UDP, routing, and subnetting basics.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "TCP/IP, HTTP and DNS",
                "description": "Transport reliability, 3-way handshake, DNS resolution, and TLS basics.",
                "explanation": "TCP provides reliable, ordered, connection-oriented delivery via a 3-way handshake (SYN, SYN-ACK, ACK). UDP favors low-latency best-effort delivery for streaming or gaming. DNS translates human-readable domains into IP addresses.",
                "key_concepts": ["TCP 3-way handshake: SYN -> SYN-ACK -> ACK", "TCP = reliable & ordered; UDP = fast & connectionless", "DNS maps domain names to IP addresses", "HTTPS encrypts HTTP traffic with TLS"],
                "examples": [{"title": "DNS lookup flow", "code": "Browser -> Resolver -> Root -> TLD -> Authoritative NS -> IP"}],
                "questions": [
                    mcq("easy", "Which protocol provides reliable, ordered delivery of bytes between two hosts?", ["UDP", "TCP", "ICMP", "ARP"], "TCP", "TCP uses sequence numbers, acknowledgments, and retransmissions to guarantee ordered delivery.", ["Compare video streaming (UDP) vs web pages (TCP)."]),
                    mcq("medium", "What is the correct sequence of packets in the TCP three-way handshake?", ["ACK, SYN, FIN", "SYN, SYN-ACK, ACK", "GET, OK, ACK", "PING, PONG, CONNECT"], "SYN, SYN-ACK, ACK", "Client sends SYN, server replies SYN-ACK, and client confirms with ACK to establish the connection.", ["Synchronize first, then acknowledge both ways."]),
                ],
            },
        ],
    },
    {
        "slug": "operating-systems",
        "name": "Operating Systems",
        "category": "Systems & Infrastructure",
        "description": "Processes vs threads, CPU scheduling, deadlocks, synchronization, and virtual memory.",
        "knowledge_level": "Intermediate",
        "topics": [
            {
                "name": "Processes, Threads and Deadlocks",
                "description": "Address spaces, context switching, mutexes/semaphores, and Coffman deadlock conditions.",
                "explanation": "Processes have isolated memory spaces, whereas threads inside the same process share heap memory for lighter context switches—requiring synchronization primitives to prevent race conditions and deadlocks.",
                "key_concepts": ["Processes isolate address space; threads share process memory", "Race conditions occur from unsynchronized shared mutations", "4 deadlock conditions: Mutual Exclusion, Hold & Wait, No Preemption, Circular Wait", "Virtual memory enables paging and process isolation"],
                "examples": [{"title": "Deadlock prevention", "code": "Always acquire lock A before lock B across every thread to break Circular Wait."}],
                "questions": [
                    mcq("easy", "What do multiple threads within the same process share?", ["CPU registers", "Stack frame per call", "Address space (heap, code, open files)", "Thread ID"], "Address space (heap, code, open files)", "Threads share code and heap memory within their parent process while maintaining separate stacks and registers.", ["Why is communication between threads faster than IPC?"]),
                    mcq("hard", "Which of the following is NOT one of the four Coffman conditions necessary for deadlock?", ["Mutual exclusion", "Hold and wait", "Preemption allowed freely", "Circular wait"], "Preemption allowed freely", "Deadlock requires **No Preemption**; if resources can be safely preempted, deadlock cannot persist.", ["Review the four Coffman conditions carefully."]),
                ],
            },
        ],
    },
]
