using System;

class Program
{
    static int Square(int x)
    {
        return x * x;
    }

    static void Main()
    {
        int total = 0;
        int[] values = new int[] { 1, 2, 3, 4 };
        foreach (int v in values)
        {
            total += Square(v);
        }
        Console.WriteLine(total);
    }
}
