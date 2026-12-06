using System;
using System.Collections.Generic;

class Program
{
    static void Main()
    {
        List<int> scores = new List<int> { 70, 85, 90 };
        int total = 0;
        int i = 0;
        while (i < scores.Count)
        {
            total += scores[i];
            i++;
        }
        double average = (double)total / scores.Count;
        Console.WriteLine(total);
        if (average >= 80.0)
        {
            Console.WriteLine("pass");
        }
        else
        {
            Console.WriteLine("fail");
        }
    }
}
