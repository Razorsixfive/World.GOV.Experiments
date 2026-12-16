using System.Buffers.Binary;
using System.Diagnostics;
using System.Text.Json;
using World.GOV.Core.Government;
using World.GOV.Tooling;

internal static class Program
{
    private const int Limit = 65536;
    private static readonly Stream Input = Console.OpenStandardInput(), Output = Console.OpenStandardOutput();

    private static JsonElement Read(int id)
    {
        Span<byte> header = stackalloc byte[4];
        Input.ReadExactly(header);
        var size = BinaryPrimitives.ReadInt32BigEndian(header);
        if (size is < 1 or > Limit) throw new InvalidDataException();
        var body = new byte[size];
        Input.ReadExactly(body);
        using var doc = JsonDocument.Parse(body, new() { MaxDepth = 2 });
        var r = doc.RootElement;
        if (r.GetArrayLength() is < 3 or > 6 || r[0].GetInt32() != 1 || r[1].GetInt32() != id)
            throw new InvalidDataException();
        return r.Clone();
    }

    private static void Reply(int id, object result)
    {
        var bytes = JsonSerializer.SerializeToUtf8Bytes(result);
        if (bytes.Length > 4 * 1024 * 1024) throw new InvalidDataException();
        Span<byte> header = stackalloc byte[9];
        for (int i = 0; i < bytes.Length;)
        {
            var n = Math.Min(Limit - 5, bytes.Length - i);
            BinaryPrimitives.WriteInt32BigEndian(header, n + 5);
            BinaryPrimitives.WriteInt32BigEndian(header[4..], id);
            header[8] = (byte)(i + n == bytes.Length ? 1 : 0);
            Output.Write(header);
            Output.Write(bytes.AsSpan(i, n));
            i += n;
        }
        Output.Flush();
    }

    private static int Main(string[] args)
    {
        try
        {
            using var timeout = new CancellationTokenSource(TimeSpan.FromMinutes(10));
            var token = timeout.Token;
            using var process = Process.GetCurrentProcess();
            if (OperatingSystem.IsWindows() || OperatingSystem.IsLinux())
            {
                var mask = (long)process.ProcessorAffinity;
                var first = mask & -mask;
                mask ^= first;
                process.ProcessorAffinity = (nint)(first | (mask & -mask));
            }
            using var watchdog = new Timer(_ =>
            {
                process.Refresh();
                if (token.IsCancellationRequested || process.WorkingSet64 > 2L << 30 ||
                    process.TotalProcessorTime > TimeSpan.FromMinutes(20)) Environment.Exit(3);
            }, null, 0, 250);
            var hello = Read(0);
            if (hello.GetArrayLength() != 3 || hello[2].GetString() != "discover") return 2;
            ContentProfiles.Selection? selection = args.Length switch
            {
                1 => null,
                4 => new(args[1], args[2], args[3], null, null),
                6 => new(args[1], args[2], args[3], args[4], args[5]),
                _ => throw new InvalidDataException()
            };
            var env = SimulationEnvironment.Discover(args[0], selection, token);
            var identity = env.Capabilities.Identity;
            Reply(0, new { Protocol = 1, Runtime = Environment.Version.ToString(), env.Capabilities });
            int episodes = 0;
            for (int id = 1; id <= 2600; id++)
            {
                var r = Read(id);
                switch (r[2].GetString(), r.GetArrayLength())
                {
                    case ("reset", 5) when ++episodes <= 10:
                        Reply(id, env.Reset(new(identity, r[3].GetUInt32(), r[4].GetInt32()), token));
                        break;
                    case ("step", 6):
                        Reply(id, env.Step(new(r[3].GetString()!, r[4].GetString()!, r[5].GetString()!), token));
                        break;
                    case ("trace", 3) when ++episodes <= 10:
                        var s = env.Snapshot();
                        var replay = env.Replay(s.Observation.Episode, s.Actions, s.Observation.StateSha256, token);
                        if (JsonSerializer.Serialize(replay) != JsonSerializer.Serialize(s)) return 2;
                        Reply(id, replay);
                        break;
                    case ("close", 3):
                        Reply(id, true);
                        return 0;
                    default: return 2;
                }
            }
        }
        catch (Exception) { Console.Error.WriteLine("Laboratory session rejected."); }
        return 2;
    }
}
