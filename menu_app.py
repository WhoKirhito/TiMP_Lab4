import re
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import time, datetime
import webbrowser
import tempfile
import os


# ==================== ЛОГГЕР ====================
class Logger:
    def __init__(self):
        if not os.path.exists("logs"):
            os.makedirs("logs")
    
    def log_error(self, msg):
        with open("logs/errors.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now()} - ERROR - {msg}\n")
    
    def log_info(self, msg):
        with open("logs/errors.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now()} - INFO - {msg}\n")


# ==================== МОДЕЛЬ ====================
class MenuItem:
    def __init__(self, name, price, prep_time):
        if not name or not name.strip():
            raise ValueError("Название не может быть пустым")
        if price <= 0:
            raise ValueError("Цена должна быть положительной")
        self.name = name.strip()
        self.price = price
        self.prep_time = prep_time
    
    def to_tuple(self):
        return (self.name, f"{self.price:.2f}", self.prep_time.strftime("%H:%M"))
    
    def __str__(self):
        return f'Меню "{self.name}" {self.price:.2f} {self.prep_time.strftime("%H:%M")}'


class MenuModel:
    def __init__(self):
        self._items = []
        self._current_file = None
        self._logger = Logger()
    
    @property
    def items(self):
        return self._items.copy()
    
    @property
    def count(self):
        return len(self._items)
    
    @property
    def current_file(self):
        return self._current_file
    
    def add(self, name, price, prep_time):
        self._items.append(MenuItem(name, price, prep_time))
    
    def delete(self, index):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        raise IndexError("Неверный индекс")
    
    def delete_by_condition(self, field, operator, value):
        """Удаление всех пунктов, удовлетворяющих условию."""
        deleted_count = 0
        i = 0
        while i < len(self._items):
            item = self._items[i]
            if self._check_condition(item, field, operator, value):
                self._items.pop(i)
                deleted_count += 1
            else:
                i += 1
        return deleted_count
    
    def _check_condition(self, item, field, operator, value):
        """Проверка, удовлетворяет ли пункт условию."""
        if field == "name":
            item_value = item.name
            if operator == "==":
                return item_value.lower() == value.lower()
        elif field == "price":
            item_value = item.price
            float_val = float(value)
            if operator == "<":
                return item_value < float_val
            elif operator == ">":
                return item_value > float_val
            elif operator == "==":
                return abs(item_value - float_val) < 0.001
        elif field == "time":
            item_value = item.prep_time
            time_val = self._parse_time(value)
            if operator == "<":
                return item_value < time_val
            elif operator == ">":
                return item_value > time_val
            elif operator == "==":
                return item_value == time_val
        return False
    
    def _parse_time(self, time_str):
        """Парсинг времени из строки ЧЧ:ММ."""
        h, m = map(int, time_str.split(':'))
        return time(h, m)
    
    def parse_line(self, line):
        line = line.strip()
        if not line:
            return None
        try:
            match = re.match(r'Меню\s+"([^"]+)"\s+([\d.]+)\s+(\d+:\d+)', line)
            if not match:
                raise ValueError("Неверный формат")
            name = match.group(1)
            price = float(match.group(2))
            h, m = map(int, match.group(3).split(':'))
            return MenuItem(name, price, time(h, m))
        except Exception as e:
            self._logger.log_error(f"Ошибка парсинга '{line}': {e}")
            return None
    
    def load(self, filename):
        self._items.clear()
        success = 0
        errors = 0
        with open(filename, 'r', encoding='utf-8') as f:
            for line in f:
                item = self.parse_line(line)
                if item:
                    self._items.append(item)
                    success += 1
                else:
                    errors += 1
        self._current_file = filename
        return success, errors
    
    def save(self, filename=None):
        target = filename or self._current_file
        if not target:
            raise ValueError("Нет файла для сохранения")
        with open(target, 'w', encoding='utf-8') as f:
            for item in self._items:
                f.write(str(item) + '\n')
        self._current_file = target
        return target
    
    def to_html(self):
        if not self._items:
            return "<p>Нет данных</p>"
        rows = ""
        for item in self._items:
            rows += f"""
                <tr>
                    <td>{item.name}</td>
                    <td>{item.price:.2f} ₽</td>
                    <td>{item.prep_time.strftime('%H:%M')}</td>
                </tr>
            """
        return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Меню</title>
<style>
    table{{border-collapse:collapse;width:100%}}
    th,td{{border:1px solid #ddd;padding:8px;text-align:left}}
    th{{background:#f2f2f2}}
    button{{padding:10px 20px;cursor:pointer}}
</style>
</head>
<body>
    <h1>Меню ресторана</h1>
    <table border="1" cellpadding="5">
        <thead><tr><th>Название</th><th>Цена</th><th>Время</th></tr></thead>
        <tbody>{rows}</tbody>
    </table>
    <p><strong>Всего: {len(self._items)}</strong></p>
    <button onclick="window.close()">Закрыть</button>
</body>
</html>"""


# ==================== КОМАНДНЫЙ ПРОЦЕССОР ====================
class CommandProcessor:
    """Обработчик команд из файла."""
    
    def __init__(self, model, logger):
        self.model = model
        self.logger = logger
    
    def process_file(self, filename):
        """Обработка файла с командами."""
        if not os.path.exists(filename):
            raise FileNotFoundError(f"Файл {filename} не найден")
        
        with open(filename, 'r', encoding='utf-8') as f:
            commands = f.readlines()
        
        results = []
        for line_num, line in enumerate(commands, 1):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            try:
                result = self._process_command(line)
                results.append(f"Строка {line_num}: {result}")
                self.logger.log_info(f"Команда выполнена: {line}")
            except Exception as e:
                error_msg = f"Строка {line_num}: Ошибка - {str(e)}"
                results.append(error_msg)
                self.logger.log_error(error_msg)
        
        return results
    
    def _process_command(self, command):
        """Обработка одной команды."""
        parts = command.split(maxsplit=1)
        if len(parts) < 2:
            raise ValueError("Неверный формат команды")
        
        cmd_type = parts[0].upper()
        args = parts[1]
        
        if cmd_type == "ADD":
            return self._cmd_add(args)
        elif cmd_type == "REM":
            return self._cmd_remove(args)
        elif cmd_type == "SAVE":
            return self._cmd_save(args)
        else:
            raise ValueError(f"Неизвестная команда: {cmd_type}")
    
    def _cmd_add(self, args):
        """ADD <name>; <price>; <time>"""
        # Парсинг CSV с разделителем ;
        fields = [f.strip() for f in args.split(';')]
        if len(fields) != 3:
            raise ValueError("Формат ADD: name; price; time")
        
        name = fields[0]
        price = float(fields[1])
        time_str = fields[2]
        
        h, m = map(int, time_str.split(':'))
        prep_time = time(h, m)
        
        self.model.add(name, price, prep_time)
        return f"Добавлен: {name}"
    
    def _cmd_remove(self, args):
        """REM <field> <operator> <value>"""
        # Парсинг: field operator value
        # Примеры: name == Пицца, price < 1000, time > 00:30
        parts = args.split()
        if len(parts) < 3:
            raise ValueError("Формат REM: field operator value")
        
        field = parts[0].lower()
        operator = parts[1]
        value = ' '.join(parts[2:])
        
        # Убираем кавычки, если есть
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        
        deleted = self.model.delete_by_condition(field, operator, value)
        return f"Удалено пунктов: {deleted}"
    
    def _cmd_save(self, args):
        """SAVE <filename>"""
        filename = args.strip()
        self.model.save(filename)
        return f"Сохранено в: {filename}"


# ==================== ДИАЛОГ ДОБАВЛЕНИЯ (VIEW) ====================
class AddDialog:
    def __init__(self, parent):
        self.result = None
        self.dlg = tk.Toplevel(parent)
        self.dlg.title("Добавить")
        self.dlg.geometry("300x180")
        self.dlg.transient(parent)
        self.dlg.grab_set()
        
        tk.Label(self.dlg, text="Название:").place(x=15, y=15)
        self.entry_name = ttk.Entry(self.dlg, width=25)
        self.entry_name.place(x=100, y=15)
        
        tk.Label(self.dlg, text="Цена:").place(x=15, y=50)
        self.entry_price = ttk.Entry(self.dlg, width=25)
        self.entry_price.place(x=100, y=50)
        
        tk.Label(self.dlg, text="Время (ЧЧ:ММ):").place(x=15, y=85)
        self.entry_time = ttk.Entry(self.dlg, width=25)
        self.entry_time.place(x=115, y=85)
        
        ttk.Button(self.dlg, text="OK", command=self._ok).place(x=80, y=130)
        ttk.Button(self.dlg, text="Отмена", command=self._cancel).place(x=170, y=130)
        
        self.entry_name.focus()
    
    def _ok(self):
        try:
            name = self.entry_name.get().strip()
            if not name:
                raise ValueError("Введите название")
            price = float(self.entry_price.get())
            if price <= 0:
                raise ValueError("Цена > 0")
            parts = self.entry_time.get().split(':')
            if len(parts) != 2:
                raise ValueError("Формат ЧЧ:ММ")
            self.result = (name, price, time(int(parts[0]), int(parts[1])))
            self.dlg.destroy()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))
    
    def _cancel(self):
        self.dlg.destroy()


# ==================== ГЛАВНОЕ ОКНО (VIEW) ====================
class MainWindow:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Управление меню - TiMP Lab4")
        self.root.geometry("650x550")
        
        self.model = MenuModel()
        self.cmd_processor = CommandProcessor(self.model, Logger())
        
        self._setup_ui()
        self._refresh()
    
    def _setup_ui(self):
        # Меню
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Файл", menu=file_menu)
        file_menu.add_command(label="Открыть", command=self._on_load)
        file_menu.add_command(label="Сохранить", command=self._on_save)
        file_menu.add_separator()
        file_menu.add_command(label="Выполнить команды...", command=self._on_execute_commands)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.root.quit)
        
        # Таблица
        columns = ("Название", "Цена", "Время")
        self.tree = ttk.Treeview(self.root, columns=columns, show="headings")
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=190)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Кнопки
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(pady=10)
        ttk.Button(btn_frame, text="Добавить", command=self._on_add).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Удалить", command=self._on_delete).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="HTML страница", command=self._on_html).pack(side=tk.LEFT, padx=5)
        
        # Статус
        self.status = ttk.Label(self.root, text="Готов", relief=tk.SUNKEN)
        self.status.pack(fill=tk.X, padx=10, pady=5)
    
    def _refresh(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        for item in self.model.items:
            self.tree.insert("", tk.END, values=item.to_tuple())
        self.status.config(text=f"Всего: {self.model.count}")
    
    def _update_status(self, msg, is_error=False):
        self.status.config(text=msg, foreground="red" if is_error else "black")
    
    def _on_load(self):
        filename = filedialog.askopenfilename(filetypes=[("Text files", "*.txt")])
        if not filename:
            return
        try:
            ok, err = self.model.load(filename)
            self._refresh()
            self._update_status(f"Загружено: {ok}, ошибок: {err}")
            if err:
                self._update_status(f"Ошибок: {err} (см. logs/errors.log)", is_error=True)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))
    
    def _on_save(self):
        try:
            if not self.model.current_file:
                f = filedialog.asksaveasfilename(defaultextension=".txt")
                if not f:
                    return
                self.model.save(f)
            else:
                self.model.save()
            self._update_status(f"Сохранён: {self.model.current_file}")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))
    
    def _on_execute_commands(self):
        """Выполнение команд из файла."""
        filename = filedialog.askopenfilename(filetypes=[("Command files", "*.txt")])
        if not filename:
            return
        
        try:
            results = self.cmd_processor.process_file(filename)
            self._refresh()
            
            # Показать результаты
            result_text = "\n".join(results)
            messagebox.showinfo("Результаты выполнения команд", result_text)
            self._update_status(f"Выполнено команд: {len(results)}")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))
            self._update_status(f"Ошибка: {str(e)}", is_error=True)
    
    def _on_add(self):
        dlg = AddDialog(self.root)
        self.root.wait_window(dlg.dlg)
        if dlg.result:
            name, price, t = dlg.result
            try:
                self.model.add(name, price, t)
                self._refresh()
                self._update_status(f"Добавлен: {name}")
            except Exception as e:
                messagebox.showerror("Ошибка", str(e))
    
    def _on_delete(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Предупреждение", "Выберите пункт")
            return
        if messagebox.askyesno("Подтверждение", "Удалить?"):
            idx = self.tree.index(sel[0])
            deleted = self.model.delete(idx)
            self._refresh()
            self._update_status(f"Удалён: {deleted.name}")
    
    def _on_html(self):
        if self.model.count == 0:
            messagebox.showinfo("Информация", "Нет данных")
            return
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', encoding='utf-8', delete=False) as f:
            f.write(self.model.to_html())
            webbrowser.open(f'file://{f.name}')
        self._update_status("HTML открыт")
    
    def run(self):
        self.root.mainloop()


# ==================== ТОЧКА ВХОДА ====================
if __name__ == "__main__":
    app = MainWindow()
    app.run()
