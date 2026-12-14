package local.mdf.lab

import android.os.Bundle
import android.util.Base64
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.*
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.text.font.FontWeight
import org.json.JSONObject

private val gap = MDF_ROW.dp

@Composable
private fun CalendarMark(color: Color, modifier: Modifier = Modifier) {
    Canvas(modifier) {
        val u = size.minDimension / 24
        drawRoundRect(color, Offset(3*u,5*u), Size(18*u,16*u), CornerRadius(3*u), Stroke(1.8f*u))
        drawLine(color, Offset(3*u,10*u), Offset(21*u,10*u), 1.8f*u)
        for (x in listOf(8,16)) drawLine(color, Offset(x*u,2*u), Offset(x*u,7*u), 2*u, StrokeCap.Round)
        drawCircle(color, 1.8f*u, Offset(9*u,15*u))
    }
}

@Composable
private fun Entry(title: String, detail: String, schedule: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    ListItem(
        headlineContent = { Text(title, style = MaterialTheme.typography.titleMedium) },
        supportingContent = { if (detail.isNotBlank()) Text(detail, color = if (schedule) colors.error else colors.onSurfaceVariant) },
        leadingContent = if (schedule) {{ CalendarMark(colors.error, Modifier.size(24.dp)) }} else null,
        trailingContent = { Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null) },
        modifier = modifier.clickable(role = Role.Button, onClick = onClick).padding(vertical = gap/2)
    )
}

@Composable
private fun Confirmation(modifier: Modifier = Modifier) {
    val tone = MaterialTheme.colorScheme.primary
    Canvas(modifier) {
        val a = size.width / 48
        drawCircle(tone.copy(alpha = .12f))
        drawLine(tone, Offset(14*a,24*a), Offset(21*a,31*a), 3*a, StrokeCap.Round)
        drawLine(tone, Offset(21*a,31*a), Offset(35*a,17*a), 3*a, StrokeCap.Round)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val flow = JSONObject(String(Base64.decode("MDF_PAYLOAD", Base64.DEFAULT), Charsets.UTF_8))
        val screens = flow.getJSONArray("screens")
        val nodes = (0 until screens.length()).map(screens::getJSONObject).associateBy { it.getString("id") }
        val schedule = flow.optString("category") == "schedule"
        setContent {
            val dark = isSystemInDarkTheme()
            val base = if (dark) darkColorScheme() else lightColorScheme()
            val surface = if (dark) Color(0xFFMDF_SURFACE_DARK) else Color(0xFFMDF_SURFACE_LIGHT)
            val ink = if (dark) Color(0xFFMDF_INK_DARK) else Color(0xFFMDF_INK_LIGHT)
            val colors = base.copy(surface = surface, background = surface, onSurface = ink, onBackground = ink,
                primary = if (dark) Color(0xFFMDF_ACCENT_DARK) else Color(0xFFMDF_ACCENT_LIGHT),
                onPrimary = surface, onSurfaceVariant = if (dark) Color(0xFFMDF_SECONDARY_DARK) else Color(0xFFMDF_SECONDARY_LIGHT),
                error = if (dark) Color(0xFFMDF_NEGATIVE_DARK) else Color(0xFFMDF_NEGATIVE_LIGHT))
            MaterialTheme(colorScheme = colors) {
                val root = nodes.keys.first()
                var path by rememberSaveable { mutableStateOf(arrayListOf(root)) }
                var moved by rememberSaveable { mutableStateOf(arrayListOf<String>()) }
                val node = nodes.getValue(path.last())
                val actions = node.getJSONArray("actions")
                val result = actions.length() == 0
                val back = { path = if (result) arrayListOf(root) else ArrayList(path.dropLast(1)) }
                BackHandler(enabled = path.size > 1, onBack = back)
                Scaffold(topBar = {
                    if (path.size > 1) {
                        TopAppBar(
                            title = { Text(node.getString("title"), Modifier.semantics { heading() }) },
                            navigationIcon = {
                                IconButton(onClick = back) {
                                    Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Quay lại")
                                }
                            }
                        )
                    }
                }) { padding ->
                    key(path.last()) {
                        Column(Modifier.padding(padding).fillMaxWidth().wrapContentWidth().widthIn(max = 640.dp).fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = MDF_SPACE.dp, vertical = 16.dp),
                            verticalArrangement = Arrangement.spacedBy(gap)) {
                            if (result) {
                                Spacer(Modifier.height(36.dp))
                                Confirmation(Modifier.size(68.dp))
                            }
                            if (path.size == 1) Text(node.getString("title"), Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.Medium)
                            val body = node.optString("body")
                            val pending = (0 until actions.length()).map(actions::getJSONObject).filter { it.getString("to") !in moved }
                            if (schedule && path.size == 2 && !result) {
                                Text(body.substringBefore(" · "), color = colors.error)
                                Spacer(Modifier.height(gap))
                                Surface(shape = RoundedCornerShape(MDF_RADIUS.dp), color = colors.primary.copy(alpha = .09f)) {
                                    Row(Modifier.fillMaxWidth().padding(20.dp), verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                                        CalendarMark(colors.primary, Modifier.size(28.dp))
                                        Column {
                                            Text("Hạn mới", color = colors.primary, style = MaterialTheme.typography.labelLarge)
                                            Text("Ngày mai", color = colors.onSurface, style = MaterialTheme.typography.titleLarge)
                                        }
                                    }
                                }
                            } else if (body.isNotBlank()) Text(if (schedule && path.size == 1 && moved.isNotEmpty())
                                pending.size.toString() + " việc cần xử lý" else body, color = colors.onSurfaceVariant, style = MaterialTheme.typography.bodyLarge)
                            Spacer(Modifier.height(gap))
                            if (result) {
                                FilledTonalButton(onClick = back, modifier = Modifier.heightIn(min = 48.dp)) { Text("MDF_RESET") }
                            }
                            pending.forEachIndexed { i, action ->
                                val go = {
                                    val dest = action.getString("to")
                                    if (schedule && path.size == 2 && nodes.getValue(dest).getString("layout") == "result")
                                        moved = ArrayList(moved + path.last())
                                    path = ArrayList(path + dest)
                                }
                                if (node.getString("layout") == "detail") {
                                    Button(onClick = go, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) { Text(action.getString("label")) }
                                } else {
                                    if (i > 0) HorizontalDivider()
                                    Entry(action.getString("label"), action.optString("detail"), schedule, go, Modifier.fillMaxWidth())
                                }
                            }
                            if (schedule && path.size == 1 && moved.isNotEmpty()) {
                                Text("Ngày mai", Modifier.semantics { heading() }, color = colors.primary, style = MaterialTheme.typography.titleMedium)
                                moved.forEach { Text(nodes.getValue(it).getString("title")) }
                            }
                        }
                    }
                }
            }
        }
    }
}
