package app.shecodes.triveni;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.widget.EditText;
import java.util.Locale;

/** The user's browser owns camera, location, Web Push, site permissions and service workers. */
public final class MainActivity extends Activity {
    private static final String PUBLIC = "https://triveni-production.up.railway.app/";
    private static final String PRESENTATION = PUBLIC + "presentation/";
    private boolean browserOpen;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        browserOpen = state != null && state.getBoolean("browserOpen");
        if (!browserOpen) open(savedWorkspace());
    }

    private String savedWorkspace() {
        String previous = getPreferences(MODE_PRIVATE).getString("origin", PUBLIC);
        return getPreferences(MODE_PRIVATE).getString("workspace", PUBLIC.equals(previous) ? PRESENTATION : previous);
    }

    private void choose() {
        String origin = savedWorkspace();
        new AlertDialog.Builder(this).setTitle("TRIVENI AI")
            .setMessage("Current workspace\n" + origin)
            .setPositiveButton("Open workspace", (dialog, which) -> open(origin))
            .setNeutralButton("Change workspace", (dialog, which) -> new AlertDialog.Builder(this)
                .setTitle("Choose workspace").setItems(new String[]{"UP RISE presentation", "Public citizen services", "Team server"},
                    (choice, index) -> { if (index == 2) configure(); else remember(index == 0 ? PRESENTATION : PUBLIC); }).show())
            .setNegativeButton("Close", (dialog, which) -> finish())
            .setOnCancelListener(dialog -> finish()).show();
    }

    private void remember(String address) {
        getPreferences(MODE_PRIVATE).edit().putString("workspace", address).apply();
        open(address);
    }

    private void configure() {
        EditText input = new EditText(this);
        input.setSingleLine();
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setHint("https://…up.railway.app");
        AlertDialog form = new AlertDialog.Builder(this).setTitle("Team presentation server")
            .setMessage("Enter the Railway HTTPS origin provided by your presenter. Both phones and the officer must use this same address.")
            .setView(input).setPositiveButton("Use server", null)
            .setNegativeButton("Back", (dialog, which) -> choose())
            .setOnCancelListener(dialog -> choose()).create();
        form.show();
        form.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view -> {
            String typed = input.getText().toString().trim().toLowerCase(Locale.ROOT);
            if (!typed.matches("https://[a-z0-9][a-z0-9-]{0,61}[a-z0-9]\\.up\\.railway\\.app(/presentation)?/?")) {
                input.setError("Use the Railway HTTPS address, optionally ending in /presentation/."); return;
            }
            String origin = typed.endsWith("/") ? typed : typed + "/";
            form.dismiss(); remember(origin);
        });
    }

    private void open(String origin) {
        Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(origin));
        intent.addCategory(Intent.CATEGORY_BROWSABLE);
        Bundle options = new Bundle();
        options.putBinder("android.support.customtabs.extra.SESSION", null);
        options.putInt("android.support.customtabs.extra.TOOLBAR_COLOR", Color.rgb(128, 0, 32));
        options.putInt("android.support.customtabs.extra.TITLE_VISIBILITY", 1);
        intent.putExtras(options);
        try { startActivityForResult(intent, 1); browserOpen = true; }
        catch (ActivityNotFoundException unavailable) {
            new AlertDialog.Builder(this).setTitle("Browser required").setMessage("Enable a browser to open TRIVENI.")
                .setPositiveButton("Back", (dialog, which) -> choose()).setOnCancelListener(dialog -> finish()).show();
        }
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state); state.putBoolean("browserOpen", browserOpen);
    }
    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == 1) {
            browserOpen = false;
            if (!isFinishing()) choose();
        }
    }
}
