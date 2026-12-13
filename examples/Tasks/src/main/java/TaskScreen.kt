package example.tasks

import androidx.compose.runtime.Composable
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.foundation.layout.Column

data class Task(val title: String, val overdue: Boolean)

@Composable
fun TaskScreen(task: Task, postpone: () -> Unit) {
    Column {
        Text(task.title)
        if (task.overdue) Button(onClick = postpone) { Text("Move to tomorrow") }
    }
}
