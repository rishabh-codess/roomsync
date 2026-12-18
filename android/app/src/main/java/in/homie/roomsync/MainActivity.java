package in.homie.roomsync;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.text.InputFilter;
import android.text.InputType;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.*;
import android.widget.*;

public class MainActivity extends Activity {
    private static final String SITE = "https://roomsync-f9ns.onrender.com";
    private FrameLayout root;
    private ScrollView home;
    private WebView web;
    private EditText area, budget;
    private ValueCallback<Uri[]> upload;
    private boolean freshPage;

    private int dp(int size) {
        return Math.round(size * getResources().getDisplayMetrics().density);
    }

    private Button action(String label, View.OnClickListener listener) {
        Button button = new Button(this);
        button.setText(label);
        button.setAllCaps(false);
        button.setTextSize(16);
        button.setMinHeight(dp(56));
        button.setBackgroundTintList(android.content.res.ColorStateList.valueOf(Color.rgb(9,105,117)));
        button.setTextColor(Color.WHITE);
        button.setOnClickListener(listener);
        return button;
    }

    private EditText input(String hint, int length) {
        EditText field = new EditText(this);
        field.setSingleLine();
        field.setHint(hint);
        field.setMinHeight(dp(60));
        field.setFilters(new InputFilter[]{new InputFilter.LengthFilter(length)});
        return field;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);
        setContentView(root);
        if (Build.VERSION.SDK_INT >= 35) {
            root.setOnApplyWindowInsetsListener((view, insets) -> {
                android.graphics.Insets edge = insets.getInsets(WindowInsets.Type.systemBars()
                    | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                view.setPadding(edge.left, edge.top, edge.right, edge.bottom);
                return insets;
            });
        }
        home = new ScrollView(this);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(22), dp(24), dp(22), dp(24));
        home.addView(panel);
        root.addView(home);
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.homie);
        panel.addView(logo, dp(64), dp(64));
        TextView heading = new TextView(this);
        heading.setText("HOMIE\nFind your home in Delhi NCR");
        heading.setTextSize(26);
        heading.setTextColor(Color.rgb(15,38,78));
        heading.setPadding(0,dp(12),0,dp(16));
        panel.addView(heading);
        area = input("Locality or city",100);
        budget = input("Monthly budget (₹)",8);
        budget.setInputType(InputType.TYPE_CLASS_NUMBER);
        panel.addView(area);
        panel.addView(budget);
        panel.addView(action("Find a room", v -> search("rooms")));
        panel.addView(action("Find a roommate", v -> search("people")));
        panel.addView(action("Find a paying guest room", v -> search("pg")));
        panel.addView(action("My dashboard", v -> open(SITE + "/dashboard/")));
        panel.addView(action("List a room", v -> open(SITE + "/rooms/new/")));
        Button saved = action("Restore saved search", v -> restoreSearch());
        saved.setEnabled(getPreferences(0).contains("area"));
        panel.addView(action("Save search on this phone", v -> {
            if (!validBudget()) return;
            getPreferences(0).edit().putString("area",area.getText().toString())
                .putString("budget",budget.getText().toString()).apply();
            saved.setEnabled(true);
            Toast.makeText(this,"Search saved",Toast.LENGTH_SHORT).show();
        }));
        panel.addView(saved);
        restoreSearch();
        WebView.setWebContentsDebuggingEnabled(false);
        web = new WebView(this);
        root.addView(web);
        web.setVisibility(View.GONE);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.getSettings().setSafeBrowsingEnabled(true);
        web.getSettings().setAllowFileAccessFromFileURLs(false);
        web.getSettings().setAllowUniversalAccessFromFileURLs(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return !trusted(request.getUrl());
            }
            @Override public void onReceivedSslError(WebView view, SslErrorHandler handler,
                                                     android.net.http.SslError error) {
                handler.cancel();
            }
            @Override public void onPageFinished(WebView view, String url) {
                if (freshPage) {
                    view.clearHistory();
                    freshPage = false;
                }
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (!request.isForMainFrame()) return;
                showHome();
                Toast.makeText(MainActivity.this,"Couldn’t connect. Check your connection and try again.",Toast.LENGTH_LONG).show();
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> result, FileChooserParams params) {
                if (upload != null) upload.onReceiveValue(null);
                upload = result;
                Intent pick = new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*")
                    .addCategory(Intent.CATEGORY_OPENABLE)
                    .putExtra(Intent.EXTRA_ALLOW_MULTIPLE,params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                startActivityForResult(pick,1);
                return true;
            }
        });
        if (state != null && state.getBoolean("browsing") && web.restoreState(state) != null) {
            home.setVisibility(View.GONE);
            web.setVisibility(View.VISIBLE);
        }
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0,this::navigateBack);
        }
    }

    private void restoreSearch() {
        area.setText(getPreferences(0).getString("area",""));
        budget.setText(getPreferences(0).getString("budget",""));
    }

    private boolean validBudget() {
        String value = budget.getText().toString();
        if (value.isEmpty() || (value.matches("[0-9]{1,8}") && Integer.parseInt(value) > 0
                && Integer.parseInt(value) <= 10000000)) return true;
        budget.setError("Enter ₹1 to ₹10,000,000 or leave blank");
        return false;
    }

    private void search(String category) {
        if (!validBudget()) return;
        open(Uri.parse(SITE + "/" + category + "/").buildUpon()
            .appendQueryParameter("location",area.getText().toString().trim())
            .appendQueryParameter("budget",budget.getText().toString()).build().toString());
    }

    private boolean trusted(Uri uri) {
        return "https".equals(uri.getScheme()) &&
            Uri.parse(SITE).getEncodedAuthority().equals(uri.getEncodedAuthority());
    }

    private void open(String url) {
        if (!trusted(Uri.parse(url))) return;
        home.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        freshPage = true;
        web.loadUrl(url);
    }

    private void showHome() {
        web.setVisibility(View.GONE);
        home.setVisibility(View.VISIBLE);
    }

    private void navigateBack() {
        if (home.isShown()) finish();
        else if (web.canGoBack()) web.goBack();
        else showHome();
    }

    @Override public void onBackPressed() { navigateBack(); }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code,result,data);
        if (code != 1 || upload == null) return;
        Uri[] files = null;
        if (result == RESULT_OK && data != null) {
            if (data.getClipData() != null) {
                files = new Uri[data.getClipData().getItemCount()];
                for (int i=0; i<files.length; i++) files[i] = data.getClipData().getItemAt(i).getUri();
            } else if (data.getData() != null) files = new Uri[]{data.getData()};
        }
        if (files != null) {
            for (Uri file : files) {
                if (file == null || !"content".equals(file.getScheme()) || files.length > 8) {
                    files = null;
                    break;
                }
            }
        }
        upload.onReceiveValue(files);
        upload = null;
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putBoolean("browsing",web.isShown());
        if (web.isShown()) web.saveState(state);
    }

    @Override protected void onDestroy() {
        if (upload != null) upload.onReceiveValue(null);
        root.removeView(web);
        web.destroy();
        super.onDestroy();
    }
}
