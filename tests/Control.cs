using System.Diagnostics;
using System.Text.Json;
using System.Text.Json.Nodes;
using World.GOV.Tooling;

// Independent test oracle. No submitted receipt, state import or approval.
if (args.Length != 3) return 2;
using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(90));
using var process = Process.GetCurrentProcess();
if (OperatingSystem.IsWindows() || OperatingSystem.IsLinux())
{
    long mask = (long)process.ProcessorAffinity;
    long first = mask & -mask;
    mask ^= first;
    process.ProcessorAffinity = (nint)(first | (mask & -mask));
}
var token = timeout.Token;
var identity = SimulationEnvironment.Discover(args[0], null, token).Capabilities.Identity;
var plan = new InvestigationPlan(args[1], new(identity, 4202, 64), "administrative-closure", Paths: 1);
var report = VerifiedExploit.Capture(args[0], new(plan, null), null, token);
if (report.ExploitId != "GOV-EXP-OriginalOverrunDisclosure" || report.Difference?.Step != 9)
    return 3;
var expected = report.Search!.Paths.Single().Final;
using var file = File.OpenRead(args[2]);
if (file.Length is < 1 or > 10485760) return 4;
var bytes = new byte[file.Length];
file.ReadExactly(bytes);
var artifact = JsonNode.Parse(bytes, documentOptions: new() { AllowDuplicateProperties = false, MaxDepth = 32 });
if (artifact?["build"]?["engine"]?.GetValue<string>() != args[1] ||
    !JsonNode.DeepEquals(artifact["snapshot"], JsonSerializer.SerializeToNode(expected))) return 5;
Console.WriteLine($"{report.ExploitId} step 9, complete snapshot matched at {expected.Observation.Step}");
return 0;
