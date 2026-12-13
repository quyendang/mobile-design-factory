"""Reproduce the Trails study input, independent of the generic MDF runtime."""
from pathlib import Path
import json

directory=Path(__file__).parent
def write(name,value):
    (directory/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n")

def ref(key,location,pattern,observation,lesson):
    article="ipha44f57caa" if key=="transit" else "iph3d7ebd491"
    return dict(id=key,app="Apple Maps",platform="iOS",os="iOS 27 guide",screen=location,pattern=pattern,
        provider="official",source="https://support.apple.com/en-au/guide/iphone/"+article+"/ios",
        location=location,viewed=True,observed=observation,reason=lesson,relevance=.9,
        kind="product",restrictions="Source link only. Do not redistribute imagery.",observedOn="2026-12-12")

refs=[
    ref("browse","Browse and save hikes, search results","filters",
        "Bên trên là bản đồ, bên dưới có bộ lọc ngay trước danh sách. Mỗi dòng có một hình tuyến nhỏ bên phải.",
        "Cho phép giảm số lựa chọn trước khi xem chi tiết."),
    ref("detail","Browse and save hikes, Fairy Falls","action hierarchy",
        "Khoảng cách và đường biểu diễn độ cao ở dưới bản đồ. Hai hành động lưu và chỉ đường nằm cạnh nhau ở đáy.",
        "Tách thông số khỏi thao tác lưu. Bản mẫu không cần chỉ đường."),
    ref("custom","Create your own walking or hiking route","progressive disclosure",
        "Đường màu xanh chiếm phần trên. Trong bảng bên dưới, quãng đường đậm hơn thời gian và có biểu đồ dốc.",
        "Phân cấp thông số thay vì gán trọng lượng đều nhau."),
    ref("transit","Get transit directions, Golden Gate Bridge","time first",
        "Thẻ phương án phía dưới ghi 45 min nổi bật cạnh giá. Nút GO ở bên phải, các chặng nằm bên dưới.",
        "Khi quỹ thời gian chặt, ưu tiên phút và vẫn cho thấy thông tin phụ.")
]
write("evidence.json",dict(references=refs,dna=dict(adopt="Đưa thời gian lên trước. Chỉ để một thao tác chính ở bước lưu.",
    avoid="Bản đồ không có tọa độ thật, biểu đồ dốc không có dữ liệu và chỉ dẫn giả.",
    rationale="Ba tuyến có thời lượng, cự ly và độ leo. Người dùng có thể chọn mà không cần cấp vị trí.",
    platform="Dùng điều hướng hệ thống và chữ co giãn. Không phụ thuộc màu để phân biệt tuyến.",
    unknown="Chưa biết nhu cầu dẫn đường. Không suy ra font, chuyển động hoặc API từ ảnh.")))
trails=[("river","Bờ sông",24,"2,1",8),("garden","Vườn cây",30,"2,6",12),("hill","Đồi thông",48,"3,4",95)]
def action(label,to,detail=""):
    return dict(label=label,to=to,detail=detail)
def screen(key,title,layout,body,actions,refid,why):
    return dict(id=key,title=title,layout=layout,body=body,actions=actions,refs=[refid],rationale=why)
def options(compare=False):
    return [action((f"{m} phút" if compare else n),k,
        (n+"\n" if compare else f"{m} phút   ·   ")+f"{d} km   ·   ↑ {h} m") for k,n,m,d,h in trails]
def concept(key,name,thesis,nav,interaction,advantage,cost,first):
    screens=first[:]
    for k,n,m,d,h in trails:
        screens.append(screen(k,n,"detail",f"{m} phút   ·   {d} km   ·   Leo {h} m",
            [action("Lưu tuyến","saved-"+k)],"detail","Xác nhận trước khi lưu."))
        screens.append(screen("saved-"+k,"Đã lưu","result",n+" đã được thêm vào danh sách.",[],"detail","Hiển thị chính xác tuyến đã chọn."))
    return dict(id=key,name=name,thesis=thesis,audience="Người đi bộ trước giờ làm",task="Chọn và lưu tuyến",
        navigation=nav,interaction=interaction,strengths=advantage,tradeoffs=cost,
        constraints="Dữ liệu cố định, không GPS, không lưu vĩnh viễn.",accessibility="Giữ nhãn và đơn vị khi tăng cỡ chữ.",screens=screens)
write("concepts.json",dict(concepts=[
    concept("time","Quỹ thời gian","Bắt đầu từ giới hạn thực tế.","Chọn thời gian → kết quả → chi tiết","Lọc theo giới hạn phút","Loại phương án quá dài ngay.","Thêm một bước nếu đã biết tuyến.",[
        screen("start","Bạn có bao lâu?","choice","Chọn thời gian tối đa cho chuyến đi.",
            [action("25 phút","short","1 tuyến"),action("30 phút","medium","2 tuyến"),action("60 phút","all","3 tuyến")],"transit","Giới hạn thời gian là quyết định đầu tiên."),
        *[screen(k,title,"list","Chọn tuyến để xem chi tiết.",options()[:count],"browse","Lọc trước khi xem.")
          for k,title,count in [("short","Trong 25 phút",1),("medium","Trong 30 phút",2),("all","Trong 60 phút",3)]]]),
    concept("browse","Sổ tuyến","Người quen địa điểm có thể tìm theo tên.","Danh sách → chi tiết","Chọn trực tiếp","Ít bước, dễ quét.","Cần tự kiểm tra thời lượng.",[
        screen("start","Chọn tuyến","list","3 tuyến gần đây",options(),"browse","Tên là khóa nhận diện.")]),
    concept("compare","Đặt cạnh nhau","Cân nhắc độ dốc khi thời lượng tương tự.","Bảng so sánh → chi tiết","Đối chiếu từng thuộc tính","So thời lượng với độ leo.","Cần nhiều chiều ngang.",[
        screen("start","So sánh tuyến","compare","Thời gian đi bộ và độ leo.",options(True),"custom","Ưu tiên một chỉ số cho mỗi phương án.")])
]))
