using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace PatchInstaller;

// Buildpatch v0.7.0 Standard Production Chassis
// Single Source of Truth layout, High-DPI PerMonitorV2 mathematical scaling, FontCache,
// vector Alex Brush SignatureLink, virtual-DPI RenderSurface, and automated probe matrix.

static class Engine {
    public static string Title => "Game Name - Việt hóa";
    public static string Build => "STEAM BUILD 00000000";
    public static string ExeName => "TargetGame.exe";

    public static Stream OpenResource(string fileName) {
        var asm = Assembly.GetExecutingAssembly();
        string full = $"PatchInstaller.{fileName}";
        return asm.GetManifestResourceStream(full)
            ?? throw new FileNotFoundException($"Missing embedded resource: {full}");
    }

    public static string DetectDefaultPath() => @"C:\Program Files (x86)\Steam\steamapps\common\TargetGame";
    public static string Install(string root, Action<string>? status = null) => throw new InvalidOperationException("Wire Engine.Install for this project.");
    public static string Uninstall(string root, Action<string>? status = null) => throw new InvalidOperationException("Wire Engine.Uninstall for this project.");
}

static class FontCache {
    static readonly Dictionary<(string, float, FontStyle), Font> cache = new();
    public static Font Get(string family, float px, FontStyle style = FontStyle.Regular) {
        float rpx = (float)Math.Round(px, 1);
        var key = (family, rpx, style);
        if (!cache.TryGetValue(key, out var font)) {
            cache[key] = font = new Font(family, rpx, style, GraphicsUnit.Pixel);
        }
        return font;
    }
}

sealed class SignatureLink : Control {
    const string Caption = "Syrin.online";
    const double RainbowPhase = 0.045;
    const float Amplitude = 1.2f;
    static readonly Lazy<(PointF[] Points, byte[] Types, RectangleF Bounds)> Outline = new(BuildOutline);
    static readonly float[] Stops = Enumerable.Range(0, 25).Select(i => i / 24f).ToArray();
    readonly System.Windows.Forms.Timer timer = new() { Interval = 16 };
    readonly Stopwatch clock = new();
    readonly Color[] colors = new Color[Stops.Length];
    PointF[]? warped;
    GraphicsPath? visibleInk;
    float scale = 1;
    double? probeTime;
    bool pressed, disposing;

    internal SignatureLink() {
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer
            | ControlStyles.SupportsTransparentBackColor | ControlStyles.Selectable | ControlStyles.ResizeRedraw, true);
        SetStyle(ControlStyles.StandardClick | ControlStyles.StandardDoubleClick, false);
        Text = AccessibleName = Caption;
        AccessibleRole = AccessibleRole.Link;
        BackColor = Color.Transparent;
        Cursor = Cursors.Hand;
        TabStop = true;
        timer.Tick += (_, _) => Invalidate();
    }

    static (PointF[], byte[], RectangleF) BuildOutline() {
        using var stream = Engine.OpenResource("AlexBrush-Regular.ttf");
        using var memory = new MemoryStream();
        stream.CopyTo(memory);
        byte[] data = memory.ToArray();
        var pin = GCHandle.Alloc(data, GCHandleType.Pinned);
        try {
            using var collection = new PrivateFontCollection();
            collection.AddMemoryFont(pin.AddrOfPinnedObject(), data.Length);
            using var family = new FontFamily("Alex Brush", collection);
            using var format = StringFormat.GenericTypographic;
            using var path = new GraphicsPath(FillMode.Winding);
            path.AddString(Caption, family, (int)FontStyle.Regular, 64f, PointF.Empty, format);
            path.Flatten(null, 0.25f);
            if (path.PointCount == 0) throw new InvalidDataException("Không vẽ được chữ ký Alex Brush.");
            return (path.PathPoints, path.PathTypes, path.GetBounds());
        } finally { pin.Free(); }
    }

    float Inset => 4f * scale;
    float WaveDepth => Amplitude * scale;
    float InkScale => Math.Min((Width - 2 * Inset) / Outline.Value.Bounds.Width,
        (Height - 2 * (Inset + WaveDepth)) / Outline.Value.Bounds.Height);

    internal void SetScale(float value) {
        scale = value;
        visibleInk?.Dispose();
        visibleInk = null;
        Invalidate();
    }

    internal Size InkEnvelope() {
        var bounds = Outline.Value.Bounds;
        return new Size((int)Math.Ceiling(bounds.Width * InkScale + 2 * scale),
            (int)Math.Ceiling(bounds.Height * InkScale + 2 * (WaveDepth + scale)));
    }

    internal void SetProbeTime(double seconds) { probeTime = seconds; SyncAnimation(); }

    internal void SyncAnimation() {
        if (disposing) return;
        bool animate = probeTime is null && IsHandleCreated && Visible
            && FindForm() is { Visible: true, WindowState: not FormWindowState.Minimized };
        timer.Enabled = animate;
        if (animate) clock.Start(); else clock.Stop();
    }

    protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); SyncAnimation(); }
    protected override void OnHandleDestroyed(EventArgs e) {
        if (!disposing) { timer.Stop(); clock.Stop(); }
        base.OnHandleDestroyed(e);
    }
    protected override void OnVisibleChanged(EventArgs e) { base.OnVisibleChanged(e); SyncAnimation(); }
    protected override void OnGotFocus(EventArgs e) { base.OnGotFocus(e); Invalidate(); }
    protected override void OnLostFocus(EventArgs e) { base.OnLostFocus(e); Invalidate(); }

    static Color Rainbow(double hue) {
        hue -= 6 * Math.Floor(hue / 6);
        double f = hue - Math.Floor(hue);
        const double low = .52;
        double q = 1 - f * (1 - low), t = low + f * (1 - low);
        var (r, g, b) = (int)hue switch {
            0 => (1d, t, low), 1 => (q, 1d, low), 2 => (low, 1d, t),
            3 => (low, q, 1d), 4 => (t, low, 1d), _ => (1d, low, q)
        };
        return Color.FromArgb((int)(r * 255), (int)(g * 255), (int)(b * 255));
    }

    protected override void OnPaint(PaintEventArgs e) {
        var (points, types, bounds) = Outline.Value;
        float factor = InkScale;
        if (factor <= 0) return;
        float width = factor * bounds.Width;
        float left = (Width - width) / 2f;
        float top = (Height - factor * bounds.Height) / 2f;
        double time = probeTime ?? clock.Elapsed.TotalSeconds;
        warped ??= new PointF[points.Length];
        for (int i = 0; i < points.Length; i++) {
            float x = (points[i].X - bounds.Left) * factor;
            float wave = WaveDepth * (float)Math.Sin(Math.Tau * (x / (60 * scale) - time / 3.8));
            warped[i] = new PointF(left + x, top + (points[i].Y - bounds.Top) * factor + wave);
        }
        visibleInk?.Dispose();
        visibleInk = new GraphicsPath(warped, types, FillMode.Winding);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using var stroke = new Pen(Color.FromArgb(235, 18, 27, 39), 1.7f * scale) { LineJoin = LineJoin.Round };
        e.Graphics.DrawPath(stroke, visibleInk);
        using var fill = new LinearGradientBrush(new RectangleF(left, 0, width, Height), Color.White, Color.White, LinearGradientMode.Horizontal);
        for (int i = 0; i < colors.Length; i++) colors[i] = Rainbow(6 * Stops[i] - time * RainbowPhase / .032);
        fill.InterpolationColors = new ColorBlend(Stops.Length) { Colors = colors, Positions = Stops };
        e.Graphics.FillPath(fill, visibleInk);
        if (Focused && ShowFocusCues) {
            using var focus = new Pen(Color.FromArgb(249, 241, 211), Math.Max(1, scale));
            float y = visibleInk.GetBounds().Bottom + 1.8f * scale;
            e.Graphics.DrawLine(focus, left, y, left + width, y);
        }
    }

    bool OnInk(Point p) => visibleInk?.IsVisible(p) == true;

    protected override void WndProc(ref Message m) {
        if (m.Msg == 0x0084) {
            long point = m.LParam.ToInt64();
            if (!OnInk(PointToClient(new Point(unchecked((short)point), unchecked((short)(point >> 16)))))) {
                m.Result = (IntPtr)(-1);
                return;
            }
        }
        base.WndProc(ref m);
    }

    protected override void OnMouseDown(MouseEventArgs e) {
        pressed = e.Button == MouseButtons.Left && OnInk(e.Location);
        if (pressed) Focus();
        base.OnMouseDown(e);
    }

    protected override void OnMouseUp(MouseEventArgs e) {
        bool activate = pressed && e.Button == MouseButtons.Left && OnInk(e.Location);
        pressed = false;
        base.OnMouseUp(e);
        if (activate) OnClick(EventArgs.Empty);
    }

    protected override bool ProcessDialogKey(Keys keyData) {
        if (Focused && keyData == Keys.Enter) { OnClick(EventArgs.Empty); return true; }
        return base.ProcessDialogKey(keyData);
    }

    protected override void OnKeyDown(KeyEventArgs e) {
        if (e.KeyData == Keys.Space) { e.SuppressKeyPress = true; OnClick(EventArgs.Empty); }
        base.OnKeyDown(e);
    }

    protected override void Dispose(bool disposing) {
        if (disposing && !this.disposing) {
            this.disposing = true;
            timer.Dispose();
            visibleInk?.Dispose();
            visibleInk = null;
        }
        base.Dispose(disposing);
    }
}

sealed class MainForm : Form {
    readonly Panel dock = new();
    readonly Label folder = new();
    readonly Label build = new();
    readonly TextBox path = new();
    readonly Button browse = new();
    readonly Button install = new();
    readonly Button uninstall = new();
    readonly Label status = new();
    readonly SignatureLink sig = new();
    readonly Button close = new();
    bool busy;
    float currentScale = 1.0f;
    readonly int forcedDpi;
    readonly Size? forcedWorkArea;
    bool applyingLayout;
    const int WS_MINIMIZEBOX = 0x00020000;

    [DllImport("user32.dll")] static extern bool ReleaseCapture();
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr hWnd, int msg, IntPtr wParam, IntPtr lParam);

    protected override CreateParams CreateParams {
        get {
            var cp = base.CreateParams;
            cp.Style |= WS_MINIMIZEBOX;
            return cp;
        }
    }

    public MainForm(int forcedDpi = 0, Size? forcedWorkArea = null) {
        this.forcedDpi = forcedDpi;
        this.forcedWorkArea = forcedWorkArea;

        // R1: Disable WinForms unmanaged AutoScaling completely
        AutoScaleMode = AutoScaleMode.None;
        ClientSize = new Size(1024, 576);

        Text = Engine.Title;
        FormBorderStyle = FormBorderStyle.None;
        MinimizeBox = true;
        MaximizeBox = false;
        ShowInTaskbar = true;
        StartPosition = FormStartPosition.CenterScreen;
        DoubleBuffered = true;
        KeyPreview = true;
        ResizeRedraw = true;
        BackgroundImageLayout = ImageLayout.Stretch;

        try {
            using var bsz = Assembly.GetExecutingAssembly().GetManifestResourceStream("PatchInstaller.background.png");
            if (bsz != null) BackgroundImage = Image.FromStream(bsz);
        } catch {}

        try {
            using var isz = Assembly.GetExecutingAssembly().GetManifestResourceStream("PatchInstaller.app.ico");
            if (isz != null) Icon = new Icon(isz);
        } catch {}

        close.Text = "×";
        close.FlatStyle = FlatStyle.Flat;
        close.TabStop = false;
        close.ForeColor = Color.FromArgb(230, 220, 210);
        close.BackColor = Color.FromArgb(120, 20, 20, 20);
        close.Cursor = Cursors.Hand;
        close.FlatAppearance.BorderSize = 0;
        close.Click += (_, _) => TryClose();
        Controls.Add(close);

        dock.BackColor = Color.FromArgb(236, 14, 18, 14);
        Controls.Add(dock);
        close.BringToFront();

        folder.Text = "THƯ MỤC CÀI GAME";
        folder.BackColor = Color.Transparent;
        folder.ForeColor = Color.FromArgb(224, 211, 194);
        folder.AutoSize = false;
        folder.UseMnemonic = false;

        build.Text = Engine.Build;
        build.ForeColor = Color.FromArgb(180, 195, 170);
        build.TextAlign = ContentAlignment.MiddleRight;
        build.AutoEllipsis = true;
        build.AutoSize = false;
        build.UseMnemonic = false;
        build.BackColor = Color.Transparent;

        path.BorderStyle = BorderStyle.FixedSingle;
        path.BackColor = Color.FromArgb(30, 36, 30);
        path.ForeColor = Color.FromArgb(240, 240, 240);
        path.Text = Engine.DetectDefaultPath();
        path.AutoSize = false;
        path.TextChanged += (_, _) => { path.SelectionStart = 0; path.ScrollToCaret(); };

        browse.Text = "DUYỆT";
        browse.FlatStyle = FlatStyle.Flat;
        browse.BackColor = Color.FromArgb(48, 58, 48);
        browse.ForeColor = Color.FromArgb(230, 230, 230);
        browse.Cursor = Cursors.Hand;
        browse.FlatAppearance.BorderSize = 0;
        browse.Click += (_, _) => PickFolder();

        uninstall.Text = "GỠ CÀI ĐẶT";
        uninstall.FlatStyle = FlatStyle.Flat;
        uninstall.BackColor = Color.FromArgb(70, 35, 35);
        uninstall.ForeColor = Color.FromArgb(240, 210, 210);
        uninstall.Cursor = Cursors.Hand;
        uninstall.FlatAppearance.BorderSize = 0;
        uninstall.Click += async (_, _) => await Run(false);

        install.Text = "CÀI ĐẶT";
        install.FlatStyle = FlatStyle.Flat;
        install.BackColor = Color.FromArgb(38, 92, 54);
        install.ForeColor = Color.FromArgb(255, 255, 255);
        install.Cursor = Cursors.Hand;
        install.FlatAppearance.BorderSize = 0;
        install.Click += async (_, _) => await Run(true);

        status.ForeColor = Color.FromArgb(203, 215, 196);
        status.BackColor = Color.Transparent;
        status.Text = "Sẵn sàng cài đặt";
        status.AutoSize = false;
        status.AutoEllipsis = true;
        status.UseMnemonic = false;

        sig.Click += (_, _) => Process.Start(new ProcessStartInfo("https://syrin.online/") { UseShellExecute = true });

        dock.Controls.AddRange([folder, build, path, browse, install, uninstall, status]);
        Controls.Add(sig);
        sig.BringToFront();

        AcceptButton = install;
        path.TabIndex = 0;
        browse.TabIndex = 1;
        install.TabIndex = 2;
        uninstall.TabIndex = 3;

        MouseDown += Drag;
        KeyDown += (_, e) => { if (e.KeyCode == Keys.Escape && !busy) TryClose(); };

        ApplyCurrentDpiLayout();
        path.SelectionStart = 0;
        path.SelectionLength = 0;
    }

    protected override void OnHandleCreated(EventArgs e) {
        base.OnHandleCreated(e);
        if (Icon != null) {
            SendMessage(Handle, 0x0080, (IntPtr)0, Icon.Handle);
            SendMessage(Handle, 0x0080, (IntPtr)1, Icon.Handle);
        }
        ApplyCurrentDpiLayout();
        path.SelectionStart = 0;
        path.ScrollToCaret();
    }

    protected override void OnSizeChanged(EventArgs e) {
        base.OnSizeChanged(e);
        sig.SyncAnimation();
    }

    void ApplyCurrentDpiLayout(int? explicitDpi = null) {
        int dpi = explicitDpi ?? (forcedDpi > 0 ? forcedDpi : DeviceDpi);
        float rawScale = dpi / 96.0f;
        Rectangle workArea = forcedWorkArea.HasValue
            ? new Rectangle(Point.Empty, forcedWorkArea.Value)
            : Screen.FromControl(this).WorkingArea;

        // R2: Screen Clamping - never exceed 95% of available screen area
        float maxScaleW = (workArea.Width - 40) / 1024.0f;
        float maxScaleH = (workArea.Height - 60) / 576.0f;
        float clampedScale = Math.Min(rawScale, Math.Min(maxScaleW, maxScaleH));

        ApplyLayout(clampedScale);

        if (IsHandleCreated && !forcedWorkArea.HasValue) {
            Location = new Point(
                workArea.Left + (workArea.Width - ClientSize.Width) / 2,
                workArea.Top + (workArea.Height - ClientSize.Height) / 2
            );
        }
    }

    int S(float val) => (int)Math.Round(val * currentScale, MidpointRounding.AwayFromZero);

    public void ApplyLayout(float scale) {
        if (applyingLayout) return;
        applyingLayout = true;
        try {
            currentScale = scale;
            ClientSize = new Size(S(1024), S(576));

            close.Font = FontCache.Get("Segoe UI Semibold", 13f * scale, FontStyle.Bold);
            close.Bounds = new Rectangle(ClientSize.Width - S(44), S(8), S(36), S(34));

            // R5: Safe Action Dock 456 x 160 sitting above bottom-right signature cell
            dock.Bounds = new Rectangle(S(552), S(364), S(456), S(160));

            folder.Font = FontCache.Get("Segoe UI Semibold", 11.5f * scale, FontStyle.Bold);
            folder.Bounds = new Rectangle(S(18), S(12), S(170), S(20));

            build.Font = FontCache.Get("Segoe UI Semibold", 10.5f * scale, FontStyle.Bold);
            build.Bounds = new Rectangle(S(206), S(12), S(232), S(20));

            path.Font = FontCache.Get("Segoe UI", 12f * scale);
            path.Bounds = new Rectangle(S(18), S(36), S(314), S(30));

            browse.Font = FontCache.Get("Segoe UI Semibold", 12f * scale, FontStyle.Bold);
            browse.Bounds = new Rectangle(S(338), S(35), S(100), S(32));

            uninstall.Font = FontCache.Get("Segoe UI Semibold", 12f * scale, FontStyle.Bold);
            uninstall.Bounds = new Rectangle(S(18), S(76), S(120), S(40));

            install.Font = FontCache.Get("Segoe UI Semibold", 14f * scale, FontStyle.Bold);
            install.Bounds = new Rectangle(S(146), S(76), S(292), S(40));

            status.Font = FontCache.Get("Segoe UI", 11.5f * scale);
            status.Bounds = new Rectangle(S(18), S(124), dock.Width - S(36), S(28));

            sig.Bounds = new Rectangle(S(884), S(530), S(132), S(38));
            sig.SetScale(scale);

            Invalidate();
        } finally {
            applyingLayout = false;
        }
    }

    protected override void OnDpiChanged(DpiChangedEventArgs e) {
        base.OnDpiChanged(e);
        ApplyCurrentDpiLayout(e.DeviceDpiNew);
    }

    void TryClose() {
        if (busy) {
            MessageBox.Show(this, "Đang thực hiện thao tác cài đặt hoặc gỡ bỏ, vui lòng đợi.", Engine.Title, MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }
        Close();
    }

    protected override void OnFormClosing(FormClosingEventArgs e) {
        if (busy) {
            e.Cancel = true;
            MessageBox.Show(this, "Không thể đóng trong lúc đang cài đặt.", Engine.Title, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        base.OnFormClosing(e);
    }

    void Drag(object? sender, MouseEventArgs e) {
        if (e.Button == MouseButtons.Left) {
            ReleaseCapture();
            _ = SendMessage(Handle, 0xA1, (IntPtr)2, IntPtr.Zero);
        }
    }

    void PickFolder() {
        using var d = new FolderBrowserDialog {
            Description = "Chọn thư mục cài đặt game",
            ShowNewFolderButton = false,
            InitialDirectory = Directory.Exists(path.Text) ? path.Text : @"C:\Program Files (x86)\Steam\steamapps\common"
        };
        if (d.ShowDialog(this) == DialogResult.OK) {
            path.Text = d.SelectedPath;
            path.SelectionStart = 0;
            path.ScrollToCaret();
        }
    }

    async Task Run(bool isInstall) {
        string confirmMsg = isInstall ? "Cài đặt bản dịch vào thư mục game đã chọn?" : "Gỡ bỏ bản dịch và khôi phục toàn bộ tệp gốc?";
        if (MessageBox.Show(this, confirmMsg, Engine.Title, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;

        busy = true;
        install.Enabled = uninstall.Enabled = browse.Enabled = path.Enabled = false;

        try {
            var msg = await Task.Run(() => isInstall
                ? Engine.Install(path.Text, s => { try { if (IsHandleCreated && !IsDisposed) BeginInvoke(() => status.Text = s); } catch {} })
                : Engine.Uninstall(path.Text, s => { try { if (IsHandleCreated && !IsDisposed) BeginInvoke(() => status.Text = s); } catch {} }));
            status.Text = isInstall ? "Cài đặt hoàn tất" : "Đã gỡ cài đặt";
            MessageBox.Show(this, msg, "Syrin.online", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
        catch (Exception ex) {
            status.Text = "Thất bại";
            MessageBox.Show(this, ex.Message, "Lỗi", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        finally {
            busy = false;
            install.Enabled = uninstall.Enabled = browse.Enabled = path.Enabled = true;
        }
    }

    public static string ProbeLayout(int dpi, int workW = 1920, int workH = 1080) {
        using var form = new MainForm(dpi, new Size(workW, workH));

        int clientW = form.ClientSize.Width;
        int clientH = form.ClientSize.Height;
        int dockW = form.dock.Width;
        int dockH = form.dock.Height;
        int sigRight = form.sig.Right;
        int sigBottom = form.sig.Bottom;
        int statusBottom = form.status.Bottom;
        int buildWidth = TextRenderer.MeasureText(form.build.Text, form.build.Font, Size.Empty, TextFormatFlags.NoPadding | TextFormatFlags.SingleLine).Width;
        int buildBoxW = form.build.Width;
        float effectiveScale = form.currentScale;

        int folderTextW = TextRenderer.MeasureText(form.folder.Text, form.folder.Font, Size.Empty, TextFormatFlags.NoPadding | TextFormatFlags.SingleLine).Width;
        int installTextW = TextRenderer.MeasureText(form.install.Text, form.install.Font, Size.Empty, TextFormatFlags.NoPadding | TextFormatFlags.SingleLine).Width;
        int uninstallTextW = TextRenderer.MeasureText(form.uninstall.Text, form.uninstall.Font, Size.Empty, TextFormatFlags.NoPadding | TextFormatFlags.SingleLine).Width;

        bool folderHFit = form.folder.Height >= form.folder.Font.Height + 2;
        bool buildHFit = form.build.Height >= form.build.Font.Height + 2;
        bool statusHFit = form.status.Height >= form.status.Font.Height + 2;

        // R6: Closed vocabulary check
        string[] statusVariants = [
            "Sẵn sàng cài đặt",
            "Đang kiểm tra...",
            "Đang sao lưu...",
            "Đang cài đặt...",
            "Hoàn tất cài đặt!",
            "Cài đặt hoàn tất",
            "Đang khôi phục...",
            "Đã gỡ cài đặt",
            "Thất bại"
        ];
        var statusFits = new List<object>();
        bool anyStatusClipped = false;
        foreach (var s in statusVariants) {
            int sw = TextRenderer.MeasureText(s, form.status.Font, Size.Empty, TextFormatFlags.NoPadding | TextFormatFlags.SingleLine).Width;
            bool fits = sw <= form.status.Width;
            if (!fits) anyStatusClipped = true;
            statusFits.Add(new { text = s, width = sw, box_w = form.status.Width, fits });
        }

        bool clippedBottom = statusBottom > dockH - 4;
        bool clippedSig = form.sig.Left < 0 || form.sig.Top < 0 || sigRight > clientW - form.S(8) || sigBottom > clientH - form.S(8);
        bool clippedBuild = buildWidth > buildBoxW;
        bool dockIntersectsSig = form.dock.Bounds.IntersectsWith(form.sig.Bounds);
        bool fitsWorkingArea = clientW <= workW && clientH <= workH;

        bool passed = !clippedBottom && !clippedSig && !clippedBuild && !anyStatusClipped && !dockIntersectsSig && fitsWorkingArea && folderHFit && buildHFit && statusHFit;

        var result = new {
            dpi = dpi,
            raw_scale = dpi / 96.0f,
            effective_scale = effectiveScale,
            working_area = new { w = workW, h = workH },
            client = new { w = clientW, h = clientH },
            dock = new { w = dockW, h = dockH },
            text_metrics = new {
                folder = new { text_w = folderTextW, box_w = form.folder.Width, fits = folderTextW <= form.folder.Width, h_fit = folderHFit },
                build = new { text_w = buildWidth, box_w = buildBoxW, fits = !clippedBuild, h_fit = buildHFit },
                install = new { text_w = installTextW, box_w = form.install.Width, fits = installTextW <= form.install.Width },
                uninstall = new { text_w = uninstallTextW, box_w = form.uninstall.Width, fits = uninstallTextW <= form.uninstall.Width },
                status_h_fit = statusHFit,
                status_variants = statusFits
            },
            status = new { bottom = statusBottom, max_allowed = dockH - 4, clipped = clippedBottom },
            signature = new { right = sigRight, bottom = sigBottom, max_w = clientW - form.S(8), clipped = clippedSig },
            dock_intersects_sig = dockIntersectsSig,
            fits_working_area = fitsWorkingArea,
            passed = passed
        };

        form.Close();
        return JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true });
    }

    sealed class RenderSurface(MainForm form) : Panel {
        protected override void OnPaintBackground(PaintEventArgs e) {
            if (form.BackgroundImage != null) e.Graphics.DrawImage(form.BackgroundImage, ClientRectangle);
            else e.Graphics.Clear(form.BackColor);
        }
    }

    public static void RenderProbePng(int dpi, int workW, int workH, string outPngPath, double seconds = 0.0) {
        if (!double.IsFinite(seconds) || seconds is < 0 or > 120) throw new ArgumentOutOfRangeException(nameof(seconds));
        using var form = new MainForm(dpi, new Size(workW, workH)) { ShowInTaskbar = false };
        form.sig.SetProbeTime(seconds);
        var logicalSize = form.ClientSize;
        var surface = new RenderSurface(form) { Size = logicalSize };
        surface.Controls.AddRange(form.Controls.Cast<Control>().ToArray());
        form.Controls.Add(surface);
        form.Show();
        Application.DoEvents();
        using var bmp = new Bitmap(logicalSize.Width, logicalSize.Height);
        surface.DrawToBitmap(bmp, surface.ClientRectangle);
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outPngPath))!);
        bmp.Save(outPngPath, ImageFormat.Png);
        form.Close();
    }
}

static class Program {
    [DllImport("kernel32.dll")] static extern bool AttachConsole(int dwProcessId);
    [DllImport("kernel32.dll")] static extern bool SetConsoleOutputCP(uint wCodePageID);

    [STAThread]
    static int Main(string[] args) {
        AttachConsole(-1);
        try { SetConsoleOutputCP(65001); Console.OutputEncoding = Encoding.UTF8; } catch {}

        ApplicationConfiguration.Initialize();

        if (args.Length >= 5 && args[0] == "--render-probe") {
            int dpi = int.Parse(args[1]);
            int workW = int.Parse(args[2]);
            int workH = int.Parse(args[3]);
            string outPath = args[4];
            double seconds = args.Length >= 6 ? double.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture) : 0.0;
            MainForm.RenderProbePng(dpi, workW, workH, outPath, seconds);
            Console.WriteLine($"Rendered: {outPath}");
            return 0;
        }

        if (args.Length >= 2 && args[0] == "--layout-probe") {
            int dpi = int.Parse(args[1]);
            int workW = args.Length >= 3 ? int.Parse(args[2]) : 1920;
            int workH = args.Length >= 4 ? int.Parse(args[3]) : 1080;
            string json = MainForm.ProbeLayout(dpi, workW, workH);
            if (args.Length >= 5 && args[4] == "--out" && args.Length >= 6) {
                File.WriteAllText(args[5], json, new UTF8Encoding(false));
            }
            Console.WriteLine(json);
            using var doc = JsonDocument.Parse(json);
            return doc.RootElement.GetProperty("passed").GetBoolean() ? 0 : 1;
        }

        if (args.Length >= 1 && args[0] == "--layout-matrix") {
            string outReport = args.Length >= 2 ? args[1] : "dpi_matrix_report.json";
            int[] dpis = [96, 120, 144, 168, 192, 216, 240, 288];
            (int w, int h)[] resolutions = [
                (800, 600),
                (1024, 600),
                (1280, 720),
                (1366, 768),
                (1600, 900),
                (1920, 1080),
                (2560, 1440),
                (3840, 2160)
            ];

            var matrixResults = new List<JsonElement>();
            bool allPassed = true;

            foreach (var dpi in dpis) {
                foreach (var res in resolutions) {
                    string resJson = MainForm.ProbeLayout(dpi, res.w, res.h);
                    using var doc = JsonDocument.Parse(resJson);
                    bool passed = doc.RootElement.GetProperty("passed").GetBoolean();
                    if (!passed) allPassed = false;
                    matrixResults.Add(doc.RootElement.Clone());
                }
            }

            var summary = new {
                timestamp = DateTime.UtcNow.ToString("o"),
                total_cells = matrixResults.Count,
                all_passed = allPassed,
                matrix = matrixResults
            };
            string finalJson = JsonSerializer.Serialize(summary, new JsonSerializerOptions { WriteIndented = true });
            File.WriteAllText(outReport, finalJson, new UTF8Encoding(false));
            Console.WriteLine($"DPI Matrix completed. Total: {matrixResults.Count}, All Passed: {allPassed}. Written to {outReport}");
            return allPassed ? 0 : 1;
        }

        if (args.Length >= 2 && args[0] is "--install" or "--uninstall") {
            try {
                Console.WriteLine(args[0] == "--install" ? Engine.Install(args[1]) : Engine.Uninstall(args[1]));
                return 0;
            }
            catch (Exception e) {
                Console.Error.WriteLine(e.Message);
                return 1;
            }
        }

        Application.Run(new MainForm());
        return 0;
    }
}
