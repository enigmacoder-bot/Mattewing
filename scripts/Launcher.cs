using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

static class Launcher {
    [STAThread]
    static void Main() {
        string home = AppDomain.CurrentDomain.BaseDirectory;
        try {
            var start = new ProcessStartInfo(Path.Combine(home, @"runtime\pythonw.exe"),
                "-E -s -B launch.pyw");
            start.WorkingDirectory = home;
            start.UseShellExecute = false;
            using (var app = Process.Start(start)) {
                app.WaitForExit();
                if (app.ExitCode != 0)
                    throw new Exception("The application closed with code " + app.ExitCode + ".");
            }
        } catch (Exception e) {
            MessageBox.Show(e.Message + "\nExtract the entire ZIP first. See START.txt for troubleshooting.",
                "Mattewing", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
