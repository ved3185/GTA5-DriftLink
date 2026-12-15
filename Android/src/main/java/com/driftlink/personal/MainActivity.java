package com.driftlink.personal;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.LinkProperties;
import android.net.LinkAddress;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.view.View;
import android.view.WindowManager;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.Proxy;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class MainActivity extends Activity implements SensorEventListener {
    private static final String ORIGIN = "https://driftlink.local";
    private static final byte[] DISCOVERY = "DRIFTLINK/2 DISCOVER".getBytes(StandardCharsets.US_ASCII);
    private static final int DISCOVERY_PORT = 8766;
    private final ExecutorService requests = Executors.newSingleThreadExecutor();
    private final ExecutorService scans = Executors.newSingleThreadExecutor();
    private final ExecutorService inputSender = Executors.newSingleThreadExecutor();
    private volatile InputChannel inputChannel;
    private WebView web;
    private Vibrator vibrator;
    private final Handler hapticHandler = new Handler(Looper.getMainLooper());
    private int motorAmplitude;
    private boolean motorPulsed;
    private int motorBase;
    private int motorHz;
    private volatile boolean vpnMode;
    private long motorIssuedAt;
    private final Runnable motorTimeout = this::stopGameRumble;
    private SensorManager sensors;
    private Sensor steeringSensor;
    private boolean motionRequested;
    private boolean foreground;
    private boolean immersiveMode;
    private long lastSensorMs;
    private final float[] rotation = new float[9];
    private final float[] gravity = new float[3];
    private boolean gravityReady;
    private String exportJson;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        vibrator = (Vibrator) getSystemService(VIBRATOR_SERVICE);
        sensors = (SensorManager) getSystemService(SENSOR_SERVICE);
        steeringSensor = sensors.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR);
        if (steeringSensor == null) steeringSensor = sensors.getDefaultSensor(Sensor.TYPE_GRAVITY);
        if (steeringSensor == null) steeringSensor = sensors.getDefaultSensor(Sensor.TYPE_ACCELEROMETER);
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(4, 9, 25));
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setSupportMultipleWindows(false);
        web.addJavascriptInterface(new Bridge(), "DriftlinkAndroid");
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return true;
            }

            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                String url = request.getUrl().toString();
                if (!"GET".equals(request.getMethod()) || !url.startsWith(ORIGIN + "/")) return blocked();
                String path = url.substring(ORIGIN.length());
                String name;
                String mime;
                switch (path) {
                    case "/": name = "index.html"; mime = "text/html"; break;
                    case "/app.js": name = "app.js"; mime = "text/javascript"; break;
                    case "/relay.js": name = "relay.js"; mime = "text/javascript"; break;
                    case "/manifest.webmanifest": name = "manifest.webmanifest"; mime = "application/manifest+json"; break;
                    case "/apple-icon.png": name = "apple-icon.png"; mime = "image/png"; break;
                    case "/style.css": name = "style.css"; mime = "text/css"; break;
                    case "/icon.svg": name = "icon.svg"; mime = "image/svg+xml"; break;
                    default: return blocked();
                }
                try {
                    return new WebResourceResponse(mime, "utf-8", 200, "OK",
                        Collections.singletonMap("Content-Security-Policy",
                        "default-src 'self'; style-src 'self' 'unsafe-inline'; connect-src wss:; frame-src 'none'; base-uri 'none'"),
                        getAssets().open("web/" + name));
                } catch (Exception error) {
                    return blocked();
                }
            }
        });
        setContentView(web);
        web.loadUrl(ORIGIN + "/");
    }

    private static WebResourceResponse blocked() {
        return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null,
                                      new ByteArrayInputStream(new byte[0]));
    }

    private void reply(String script) {
        runOnUiThread(() -> {
            if (web != null) web.evaluateJavascript(script, null);
        });
    }

    @Override protected void onResume() {
        super.onResume();
        foreground = true;
        updateSensor();
        reply("window.driftlinkResume?.()");
    }

    @Override protected void onPause() {
        foreground = false;
        stopGameRumble();
        if (hasVibration()) vibrator.cancel();
        updateSensor();
        reply("window.driftlinkPause?.()");
        super.onPause();
    }

    @Override protected void onDestroy() {
        sensors.unregisterListener(this);
        stopGameRumble();
        closeInput();
        inputSender.shutdownNow();
        requests.shutdown();
        scans.shutdownNow();
        web.removeJavascriptInterface("DriftlinkAndroid");
        web.destroy();
        web = null;
        super.onDestroy();
    }

    @Override public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) refreshFullscreen();
    }

    private void refreshFullscreen() {
        getWindow().getDecorView().setSystemUiVisibility(immersiveMode
            ? View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN |
              View.SYSTEM_UI_FLAG_HIDE_NAVIGATION : 0);
    }

    private void updateSensor() {
        sensors.unregisterListener(this);
        gravityReady = false;
        lastSensorMs = 0;
        if (foreground && motionRequested && steeringSensor != null)
            sensors.registerListener(this, steeringSensor, 8000, 0);
    }

    @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {}

    @Override public void onSensorChanged(SensorEvent event) {
        long now = event.timestamp / 1000000;
        if (now - lastSensorMs < 8) return;
        float deltaMs = lastSensorMs == 0 ? 8 : Math.min(80, now - lastSensorMs);
        lastSensorMs = now;
        float x;
        float y;
        float z;
        if (event.sensor.getType() == Sensor.TYPE_GAME_ROTATION_VECTOR) {
            SensorManager.getRotationMatrixFromVector(rotation, event.values);
            x = rotation[6]; y = rotation[7]; z = rotation[8];
        } else {
            for (int i = 0; i < 3; i++) {
                float blend = (float) (1 - Math.exp(-deltaMs / 24.0));
                gravity[i] = event.sensor.getType() == Sensor.TYPE_ACCELEROMETER && gravityReady
                    ? gravity[i] + blend * (event.values[i] - gravity[i]) : event.values[i];
            }
            gravityReady = true;
            x = gravity[0]; y = gravity[1]; z = gravity[2];
        }
        double norm = Math.sqrt(x*x + y*y + z*z);
        if (norm < .001 || Math.hypot(x, y) / norm < .24) return;
        reply("window.driftlinkAngle?.(" + Math.toDegrees(Math.atan2(-x, y)) + ")");
    }

    private boolean hasVibration() {
        return vibrator != null && vibrator.hasVibrator();
    }

    private void stopGameRumble() {
        hapticHandler.removeCallbacks(motorTimeout);
        if (motorAmplitude > 0 && hasVibration()) vibrator.cancel();
        motorAmplitude = 0;
        motorPulsed = false;
        motorBase = 0;
        motorHz = 0;
        motorIssuedAt = 0;
    }

    private void mixGameRumble(int large, int small, int strength, int hz) {
        if (!foreground || !hasVibration()) {
            stopGameRumble();
            return;
        }
        large = Math.max(0, Math.min(255, large));
        small = Math.max(0, Math.min(255, small));
        strength = Math.max(0, Math.min(100, strength));
        hz = Math.max(6, Math.min(30, hz));
        int base = Math.round(large * strength / 100f * .85f);
        int light = Math.round(small * strength / 100f * .7f);
        int peak = Math.min(255, Math.max(base, light) + Math.min(base, light) / 4);
        if (peak == 0) {
            stopGameRumble();
            return;
        }
        boolean pulsed = light >= 8;
        peak = Math.max(1, Math.min(255, ((peak + 4) / 8) * 8));
        base = Math.min(peak, ((base + 4) / 8) * 8);
        long now = android.os.SystemClock.elapsedRealtime();
        if (peak != motorAmplitude || base != motorBase || hz != motorHz ||
                pulsed != motorPulsed || now - motorIssuedAt >= 150) {
            try {
                // The light-motor envelope has a configurable pulse rate. Hardware
                // actuator/carrier frequency depends on the phone and is not forced.
                if (vibrator.hasAmplitudeControl() && !pulsed) {
                    vibrator.vibrate(VibrationEffect.createOneShot(270, peak));
                } else {
                    int period = Math.round(1000f / (pulsed ? hz : 18));
                    int cycles = (270 + period - 1) / period;
                    if (vibrator.hasAmplitudeControl()) {
                        int on = Math.max(1, Math.round(period * .42f));
                        long[] times = new long[cycles * 2];
                        int[] levels = new int[cycles * 2];
                        for (int i = 0; i < times.length; i += 2) {
                            times[i] = on;
                            times[i + 1] = period - on;
                            levels[i] = peak;
                            levels[i + 1] = base;
                        }
                        vibrator.vibrate(VibrationEffect.createWaveform(times, levels, -1));
                    } else {
                        // Phones without amplitude control approximate intensity with duty cycle.
                        int on = Math.max(4, Math.min(period - 1, Math.round(period * peak / 255f)));
                        long[] times = new long[1 + cycles * 2];
                        for (int i = 1; i < times.length; i += 2) {
                            times[i] = on;
                            times[i + 1] = period - on;
                        }
                        vibrator.vibrate(VibrationEffect.createWaveform(times, -1));
                    }
                }
                motorAmplitude = peak;
                motorBase = base;
                motorHz = hz;
                motorPulsed = pulsed;
                motorIssuedAt = now;
            } catch (RuntimeException unavailable) {
                stopGameRumble();
                return;
            }
        }
        hapticHandler.removeCallbacks(motorTimeout);
        hapticHandler.postDelayed(motorTimeout, 250);
    }

    private void closeInput() {
        InputChannel channel = inputChannel;
        inputChannel = null;
        if (channel != null) channel.close();
    }

    private final class InputChannel {
        private final DatagramSocket socket;
        private final int generation;
        private final AtomicReference<byte[]> newest = new AtomicReference<>();
        private final AtomicBoolean sending = new AtomicBoolean();

        InputChannel(InetAddress address, int port, int generation) throws java.io.IOException {
            this.generation = generation;
            socket = new DatagramSocket();
            socket.connect(address, port);
            socket.setSoTimeout(250);
            Thread receiver = new Thread(this::receive, "driftlink-udp-ack");
            receiver.setDaemon(true);
            receiver.start();
        }

        void offer(byte[] data) {
            if (socket.isClosed()) return;
            newest.set(data);
            scheduleSend();
        }

        private void scheduleSend() {
            if (socket.isClosed() || !sending.compareAndSet(false, true)) return;
            try {
                inputSender.execute(() -> {
                    try {
                        byte[] data;
                        while (!socket.isClosed() && (data = newest.getAndSet(null)) != null) {
                            try {
                                socket.send(new DatagramPacket(data, data.length));
                            } catch (java.io.IOException ignored) {
                                // The next snapshot replaces a failed packet. No retransmission queue.
                            }
                        }
                    } finally {
                        sending.set(false);
                        if (newest.get() != null && !socket.isClosed()) scheduleSend();
                    }
                });
            } catch (java.util.concurrent.RejectedExecutionException closed) {
                sending.set(false);
            }
        }

        private void receive() {
            byte[] bytes = new byte[256];
            long lastUpdate = 0;
            long lastRumbleRevision = -1;
            while (!socket.isClosed()) {
                try {
                    DatagramPacket packet = new DatagramPacket(bytes, bytes.length);
                    socket.receive(packet);
                    JSONObject json = new JSONObject(new String(packet.getData(), 0, packet.getLength(), StandardCharsets.UTF_8));
                    long sequence = json.optLong("ack", -1);
                    long now = android.os.SystemClock.elapsedRealtime();
                    JSONArray motors = json.optJSONArray("rumble");
                    long revision = motors == null ? -1 : motors.optLong(2, -1);
                    String vibration = "null";
                    if (motors != null && motors.length() == 3 && revision >= 0 && revision < (1L << 53)) {
                        int large = motors.optInt(0, -1);
                        int small = motors.optInt(1, -1);
                        if (large >= 0 && large <= 255 && small >= 0 && small <= 255) {
                            vibration = "[" + large + "," + small + "," + revision + "]";
                        }
                    }
                    if (sequence >= 0 && sequence < (1L << 53) &&
                            (now - lastUpdate >= 35 || revision != lastRumbleRevision)) {
                        lastUpdate = now;
                        lastRumbleRevision = revision;
                        reply("window.driftlinkAck?.(" + generation + "," + sequence + "," + vibration + ")");
                    }
                } catch (SocketTimeoutException ignored) {
                } catch (org.json.JSONException ignored) {
                } catch (java.io.IOException error) {
                    // A temporarily unavailable UDP peer must not permanently kill the channel.
                    if (socket.isClosed()) break;
                    android.os.SystemClock.sleep(30);
                }
            }
        }

        boolean isOpen() { return !socket.isClosed(); }

        void close() {
            socket.close();
            newest.set(null);
        }
    }

    public final class Bridge {
        @JavascriptInterface public boolean motionAvailable() { return steeringSensor != null; }

        @JavascriptInterface public void motion(boolean start) {
            runOnUiThread(() -> { motionRequested = start; updateSensor(); });
        }

        @JavascriptInterface public void buzz(int duration) {
            runOnUiThread(() -> {
                if (foreground && hasVibration() && motorAmplitude == 0) {
                    int amplitude = vibrator.hasAmplitudeControl() ? 65 : VibrationEffect.DEFAULT_AMPLITUDE;
                    vibrator.vibrate(VibrationEffect.createOneShot(Math.max(1, Math.min(120, duration)),
                                                                   amplitude));
                }
            });
        }

        @JavascriptInterface public void gameRumble(int large, int small, int strength, int hz) {
            runOnUiThread(() -> mixGameRumble(large, small, strength, hz));
        }

        @JavascriptInterface public boolean vibrationAvailable() { return hasVibration(); }

        @JavascriptInterface public void testVibration(int strength, int hz) {
            runOnUiThread(() -> {
                if (!foreground || !hasVibration() || motorAmplitude != 0 || strength <= 0) return;
                int amplitude = Math.max(1, Math.min(255, strength * 255 / 100));
                int period = Math.round(1000f / Math.max(6, Math.min(30, hz)));
                int on = Math.max(1, period / 2);
                int cycles = Math.max(2, 330 / period);
                if (vibrator.hasAmplitudeControl()) {
                    long[] times = new long[cycles * 2];
                    int[] levels = new int[cycles * 2];
                    for (int i = 0; i < times.length; i += 2) {
                        times[i] = on; times[i + 1] = period - on;
                        levels[i] = amplitude; levels[i + 1] = 0;
                    }
                    vibrator.vibrate(VibrationEffect.createWaveform(times, levels, -1));
                } else {
                    long[] times = new long[cycles * 2 + 1];
                    for (int i = 1; i < times.length; i += 2) {
                        times[i] = on; times[i + 1] = period - on;
                    }
                    vibrator.vibrate(VibrationEffect.createWaveform(times, -1));
                }
            });
        }

        @JavascriptInterface public void immersive() {
            runOnUiThread(() -> { immersiveMode = !immersiveMode; refreshFullscreen(); });
        }

        @JavascriptInterface public void setImmersive(boolean enabled) {
            runOnUiThread(() -> { immersiveMode = enabled; refreshFullscreen(); });
        }

        @JavascriptInterface public void screenPin() {
            runOnUiThread(() -> {
                try {
                    startLockTask();
                } catch (RuntimeException denied) {
                    Toast.makeText(MainActivity.this, "Screen pinning is unavailable on this phone.",
                                   Toast.LENGTH_SHORT).show();
                }
            });
        }

        @JavascriptInterface public void discover(int id) {
            scans.execute(() -> reply("window.driftlinkDiscovery(" + id + "," + search() + ")"));
        }

        @JavascriptInterface public void setVpnMode(boolean enabled) {
            vpnMode = enabled;
        }

        @JavascriptInterface public boolean openInput(String endpoint, int port, int generation) {
            closeInput();
            try {
                URL address = new URL(endpoint);
                if (!"http".equals(address.getProtocol()) ||
                    !address.getHost().matches("[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+") ||
                    port < 1 || port > 65535) return false;
                InetAddress peer = InetAddress.getByName(address.getHost());
                if (!isAllowedPeer(peer)) return false;
                inputChannel = new InputChannel(peer, port, generation);
                return true;
            } catch (Exception ignored) {
                return false;
            }
        }

        @JavascriptInterface public boolean sendInput(String body) {
            InputChannel channel = inputChannel;
            if (channel == null || !channel.isOpen() || body.length() > 2048) return false;
            byte[] data = body.getBytes(StandardCharsets.UTF_8);
            if (data.length > 2048) return false;
            channel.offer(data);
            return true;
        }

        @JavascriptInterface public void closeInput() {
            MainActivity.this.closeInput();
        }

        @JavascriptInterface public void request(int id, String endpoint, String route, String body, String session) {
            if (!(route.equals("/pair") || route.equals("/input") || route.equals("/release") || route.equals("/suspend")) ||
                body.length() > 2048 || session.length() > 64) return;
            requests.execute(() -> {
                int status = 0;
                String data = "{}";
                boolean success = false;
                HttpURLConnection connection = null;
                try {
                    URL base = new URL(endpoint);
                    if (!(base.getProtocol().equals("http") || base.getProtocol().equals("https")) ||
                        !base.getHost().matches("[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+") ||
                        base.getPort() < 1 || base.getPort() > 65535 ||
                        base.getUserInfo() != null || !base.getFile().isEmpty()) throw new IllegalArgumentException();
                    InetAddress peer = InetAddress.getByName(base.getHost());
                    if (!(peer instanceof Inet4Address) || !isAllowedPeer(peer)) throw new IllegalArgumentException();
                    URL url = new URL(base, route);
                    connection = (HttpURLConnection) url.openConnection(Proxy.NO_PROXY);
                    connection.setInstanceFollowRedirects(false);
                    connection.setConnectTimeout(900);
                    connection.setReadTimeout(600);
                    connection.setRequestMethod("POST");
                    connection.setRequestProperty("Origin", endpoint);
                    connection.setRequestProperty("Content-Type", "application/json");
                    connection.setRequestProperty("X-Session", session);
                    connection.setDoOutput(true);
                    byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
                    connection.setFixedLengthStreamingMode(bytes.length);
                    try (OutputStream output = connection.getOutputStream()) { output.write(bytes); }
                    status = connection.getResponseCode();
                    InputStream stream = status < 400 ? connection.getInputStream() : connection.getErrorStream();
                    if (stream != null) try (InputStream input = stream) { data = readText(input, 4096); }
                    success = true;
                } catch (Exception ignored) {
                    status = 0;
                } finally {
                    if (connection != null && !success) connection.disconnect();
                }
                reply("window.driftlinkResponse(" + id + "," + status + "," + JSONObject.quote(data) + ")");
            });
        }

        @JavascriptInterface public void saveProfile(String filename, String content) {
            if (content.length() > 16384) return;
            runOnUiThread(() -> {
                exportJson = content;
                Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/json")
                    .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE, filename);
                startActivityForResult(intent, 1);
            });
        }

        @JavascriptInterface public void openProfile() {
            runOnUiThread(() -> startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .setType("*/*").addCategory(Intent.CATEGORY_OPENABLE), 2));
        }
    }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (result != RESULT_OK || data == null || data.getData() == null) return;
        try {
            if (code == 1 && exportJson != null) {
                try (OutputStream output = getContentResolver().openOutputStream(data.getData())) {
                    output.write(exportJson.getBytes(StandardCharsets.UTF_8));
                }
                exportJson = null;
            } else if (code == 2) {
                try (InputStream input = getContentResolver().openInputStream(data.getData())) {
                    reply("window.driftlinkProfile?.(" + JSONObject.quote(readText(input, 16384)) + ")");
                }
            }
        } catch (Exception error) {
            reply("window.driftlinkProfileError?.()");
        }
    }

    private static String readText(InputStream input, int limit) throws java.io.IOException {
        ByteArrayOutputStream result = new ByteArrayOutputStream();
        byte[] buffer = new byte[1024];
        int n;
        while ((n = input.read(buffer)) != -1) {
            if (result.size() + n > limit) throw new java.io.IOException("Response too large");
            result.write(buffer, 0, n);
        }
        return result.toString("UTF-8");
    }

    private static boolean isCgnat(InetAddress address) {
        byte[] ip = address.getAddress();
        return ip.length == 4 && (ip[0] & 255) == 100 && ((ip[1] & 255) >= 64 && (ip[1] & 255) <= 127);
    }

    private boolean isAllowedPeer(InetAddress peer) {
        if (!vpnMode) return isLocalPeer(peer);
        if (!isCgnat(peer)) return false;
        try {
            ConnectivityManager manager = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
            Network active = manager.getActiveNetwork();
            if (active == null) return false;
            NetworkCapabilities capabilities = manager.getNetworkCapabilities(active);
            LinkProperties properties = manager.getLinkProperties(active);
            if (capabilities == null || !capabilities.hasTransport(NetworkCapabilities.TRANSPORT_VPN) ||
                    properties == null) return false;
            for (LinkAddress address : properties.getLinkAddresses()) {
                if (isCgnat(address.getAddress())) return true;
            }
        } catch (RuntimeException unavailable) {}
        return false;
    }

    static boolean isLocalPeer(InetAddress address) {
        byte[] ip = address.getAddress();
        return ip.length == 4 && (ip[0] == 10 || (ip[0] & 255) == 172 && (ip[1] & 240) == 16 ||
            (ip[0] & 255) == 192 && (ip[1] & 255) == 168 || address.isLinkLocalAddress());
    }

    private static JSONArray search() {
        JSONArray found = new JSONArray();
        try (DatagramSocket socket = new DatagramSocket()) {
            socket.setBroadcast(true);
            socket.setSoTimeout(250);
            Set<InetAddress> targets = new HashSet<>();
            targets.add(InetAddress.getByName("255.255.255.255"));
            for (NetworkInterface network : Collections.list(NetworkInterface.getNetworkInterfaces()))
                if (network.isUp() && !network.isLoopback())
                    for (InterfaceAddress address : network.getInterfaceAddresses())
                        if (address.getBroadcast() != null) targets.add(address.getBroadcast());
            Set<String> seen = new HashSet<>();
            long deadline = android.os.SystemClock.elapsedRealtime() + 1650;
            for (int round = 0; round < 3; round++) {
                for (InetAddress target : targets) {
                    try { socket.send(new DatagramPacket(DISCOVERY, DISCOVERY.length, target, DISCOVERY_PORT)); }
                    catch (java.io.IOException ignored) {}
                }
                for (long until = android.os.SystemClock.elapsedRealtime() + 470;
                     android.os.SystemClock.elapsedRealtime() < Math.min(deadline, until);) {
                    DatagramPacket packet = new DatagramPacket(new byte[512], 512);
                    try {
                        socket.receive(packet);
                        if (!isLocalPeer(packet.getAddress()) || packet.getPort() != DISCOVERY_PORT) continue;
                        JSONObject item = new JSONObject(new String(packet.getData(), 0, packet.getLength(), StandardCharsets.UTF_8));
                        int port = item.optInt("port");
                        if (item.optInt("driftlink") != 2 || port < 1 || port > 65535) continue;
                        String address = (item.optBoolean("tls") ? "https://" : "http://") + packet.getAddress().getHostAddress() + ":" + port;
                        if (seen.add(address)) found.put(new JSONObject().put("address", address)
                            .put("name", item.optString("name", "Driftlink PC")));
                    } catch (SocketTimeoutException ignored) {
                        break;
                    } catch (org.json.JSONException ignored) {}
                }
            }
        } catch (Exception ignored) {}
        return found;
    }
}
