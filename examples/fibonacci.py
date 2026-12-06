# Article example: Fibonacci, Python to C#.
# The fibonacci function prints the sequence and returns nothing, so the
# value of the call assigned to result is None. The emitted C# program
# therefore carries result = null, wrapped in a try/catch, exactly as the
# article shows.
def fibonacci(n):
    a, b = 0, 1
    for _ in range(n):
        print(a)
        a, b = b, a + b


result = fibonacci(10)
