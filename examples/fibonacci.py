# Article example: Fibonacci, Python to C#.
# The fibonacci function returns the nth Fibonacci number; the main
# body prints the first ten values of the sequence.
def fibonacci(n):
    a = 0
    b = 1
    for _ in range(n):
        a, b = b, a + b
    return a


for i in range(10):
    print(fibonacci(i))
