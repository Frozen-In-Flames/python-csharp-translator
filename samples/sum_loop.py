def add_up(n):
    total = 0
    for i in range(1, n + 1):
        total += i
    return total


answer = add_up(10)
print(answer)
