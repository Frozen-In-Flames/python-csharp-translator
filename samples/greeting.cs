using System;

class Program
{
    static void Main()
    {
        string name = "Ada";
        int count = 3;
        for (int i = 0; i < count; i++)
        {
            Console.WriteLine($"Hello, {name} #{i}");
        }
    }
}
