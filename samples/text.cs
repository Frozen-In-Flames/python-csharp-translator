using System;

class Program
{
    static void Main()
    {
        string raw = "  hello world  ";
        string clean = raw.Trim();
        string[] parts = clean.Split(' ');
        Console.WriteLine(clean.ToUpper());
        Console.WriteLine(parts.Length);
        Console.WriteLine(parts[1]);
        Console.WriteLine(string.Join("-", parts));
    }
}
