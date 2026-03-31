# Python 快速入门（Java 开发者版）

> 只讲本项目中用到的 Python 特性，不讲你已经会的通用编程概念

## 一、5 分钟了解 Python 和 Java 的关键差异

```python
# Python 没有类型声明（但支持类型注解）
name = "张三"           # Java: String name = "张三";
age = 25               # Java: int age = 25;
scores = [90, 85, 92]  # Java: List<Integer> scores = List.of(90, 85, 92);

# Python 用缩进代替大括号
if age > 18:           # Java: if (age > 18) {
    print("成年")       #           System.out.println("成年");
                        #       }

# Python 没有分号
```

---

## 二、本项目常用的 Python 语法

### 2.1 函数定义

```python
# Python
def greet(name: str, times: int = 1) -> str:
    """这是 docstring，等价于 Java 的 JavaDoc"""
    return f"Hello {name}!" * times

# Java 对照
# public String greet(String name, int times) {
#     return "Hello " + name + "!".repeat(times);
# }
```

重点：
- `def` 定义函数（没有返回类型关键字）
- `: str` 是类型注解（可选，不强制）
- `= 1` 是默认参数值
- `-> str` 标注返回类型
- `"""..."""` 是文档字符串
- `f"..."` 是格式化字符串（类似 Java 的 `String.format`）

### 2.2 类定义

```python
# Python
class User:
    def __init__(self, name: str, age: int):  # 构造方法
        self.name = name
        self.age = age

    def greet(self) -> str:  # 实例方法（必须有 self 参数）
        return f"我是{self.name}"

user = User("张三", 25)
print(user.greet())

# Java 对照
# public class User {
#     private String name;
#     private int age;
#     public User(String name, int age) { ... }
#     public String greet() { return "我是" + this.name; }
# }
```

重点：
- `self` = Java 的 `this`，但 Python 必须显式写在参数列表第一个
- `__init__` = 构造方法

### 2.3 装饰器（Decorator）

本项目大量使用装饰器，比如 `@tool`。

```python
# 装饰器 = 一个包装函数的函数
@tool
def get_weather(city: str) -> str:
    """查询天气"""
    return "晴天 25°C"

# 等价于
def get_weather(city: str) -> str:
    """查询天气"""
    return "晴天 25°C"
get_weather = tool(get_weather)
```

Java 类比：`@tool` 类似 Spring 的 `@Service`、`@GetMapping` 等注解，
但 Python 装饰器是运行时生效的函数变换，比 Java 注解更强大。

### 2.4 列表推导式

```python
# Python 的列表推导式（非常常用）
squares = [x**2 for x in range(10)]
# Java: IntStream.range(0, 10).map(x -> x * x).boxed().toList();

# 带条件的
evens = [x for x in range(20) if x % 2 == 0]
# Java: IntStream.range(0, 20).filter(x -> x % 2 == 0).boxed().toList();
```

### 2.5 字典（dict）

```python
# Python 的 dict = Java 的 HashMap
user = {
    "name": "张三",
    "age": 25,
    "skills": ["Python", "Java"],
}

# 访问
print(user["name"])       # "张三"
print(user.get("email"))  # None（不报错）

# 遍历
for key, value in user.items():
    print(f"{key}: {value}")
```

### 2.6 解包和多重赋值

```python
# 元组解包（非常 Pythonic）
a, b = 1, 2           # Java: int a = 1; int b = 2;
a, b = b, a            # 交换值！Java 需要临时变量

# 函数返回多个值
def get_user():
    return "张三", 25
name, age = get_user()
```

### 2.7 生成器（yield）

本项目中流式输出用到了生成器。

```python
# yield 使函数变成"惰性"的，逐步产出值
def count_up(n):
    for i in range(n):
        yield i  # 每次调用 next() 返回一个值

# 使用
for num in count_up(5):
    print(num)  # 0, 1, 2, 3, 4

# 本项目中的流式输出就是这样的：
for chunk in llm.stream("你好"):
    print(chunk.content, end="")
```

Java 类比：类似 Java 的 `Iterator` 或 `Stream`，但写法更简洁。

### 2.8 with 语句（上下文管理器）

```python
# Python
with open("file.txt", "r") as f:
    content = f.read()
# f 自动关闭

# Java 对照
# try (var f = new FileReader("file.txt")) {
#     content = f.read();
# }  // 自动关闭

# 本项目中的 HTTP 请求
with requests.post(url, stream=True) as resp:
    for line in resp.iter_lines():
        print(line)
```

### 2.9 类型注解（Type Hints）

Python 3.10+ 的现代类型注解：

```python
# 基础类型
name: str = "张三"
age: int = 25
is_vip: bool = True

# 容器类型
names: list[str] = ["张三", "李四"]
scores: dict[str, int] = {"张三": 90, "李四": 85}

# 可选类型
email: str | None = None   # Java: Optional<String>

# 函数签名
def process(items: list[str], limit: int = 10) -> dict[str, int]:
    ...
```

### 2.10 Pydantic（数据模型）

本项目大量使用 Pydantic，类似 Java 的 POJO + Validation。

```python
from pydantic import BaseModel, Field

class User(BaseModel):
    name: str = Field(description="用户名")
    age: int = Field(ge=0, le=150)  # ge=大于等于, le=小于等于
    email: str | None = None

# 自动验证
user = User(name="张三", age=25)  # ✅
user = User(name="张三", age=-1)  # ❌ ValidationError

# 转 dict / JSON
user.model_dump()       # {"name": "张三", "age": 25, "email": None}
user.model_dump_json()  # '{"name":"张三","age":25,"email":null}'
```

Java 类比：
- `BaseModel` ≈ Lombok 的 `@Data` + Bean Validation
- `Field` ≈ `@NotNull`、`@Min`、`@Max` 等注解

---

## 三、包管理（uv vs Maven/Gradle）

| 操作 | Java (Maven) | Python (uv) |
|------|-------------|-------------|
| 配置文件 | `pom.xml` | `pyproject.toml` |
| 锁文件 | 无（或 Maven Wrapper） | `uv.lock` |
| 安装依赖 | `mvn install` | `uv sync` |
| 添加依赖 | 编辑 pom.xml | `uv add langchain-ollama` |
| 运行程序 | `mvn exec:java` | `uv run python main.py` |
| 虚拟环境 | 不需要 | `.venv/`（uv 自动管理） |

`uv run python xxx.py` 确保使用项目的虚拟环境和依赖。
**永远用 `uv run` 执行本项目的代码。**

---

## 四、常见踩坑点

### 坑 1：缩进错误
```python
# ❌ 混用 Tab 和空格会报 IndentationError
if True:
    print("a")  # 用4个空格
	print("b")  # 用了 Tab → 报错！

# ✅ 统一用 4 个空格
```
Cursor 编辑器默认配置已经处理好了这个问题。

### 坑 2：可变默认参数
```python
# ❌ 危险：默认参数是可变对象
def add_item(item, items=[]):
    items.append(item)
    return items
# add_item("a") → ["a"]
# add_item("b") → ["a", "b"]  ← 意外！

# ✅ 正确写法
def add_item(item, items=None):
    if items is None:
        items = []
    items.append(item)
    return items
```

### 坑 3：== vs is
```python
a = [1, 2, 3]
b = [1, 2, 3]
print(a == b)   # True（值相等）
print(a is b)   # False（不是同一个对象）
# Java 的 equals() 对应 Python 的 ==
# Java 的 == 对应 Python 的 is
```

### 坑 4：字符串是不可变的
```python
s = "hello"
# s[0] = "H"  # ❌ TypeError
s = "H" + s[1:]  # ✅ "Hello"
```

---

## 五、快速实验

在终端输入 `uv run python` 可以进入 Python 交互模式（REPL），随时试代码：

```bash
$ uv run python
>>> 1 + 1
2
>>> [x**2 for x in range(5)]
[0, 1, 4, 9, 16]
>>> exit()
```
