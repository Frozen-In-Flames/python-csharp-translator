using System;

class Program
{
    static void Main()
    {
        int score = 72;
        string label = score >= 60 ? "pass" : "fail";
        Console.WriteLine(label);
    }
}
