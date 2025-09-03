import socket
import threading
from modbus_tk import modbus_tcp, defines as cst
from modbus_tk.modbus import ModbusError
import time

# 初始化从站数量和寄存器
NUM_SLAVES = 10
NUM_REGISTERS = 100

# 保存每个从站的数据
slave_data = {i: [0] * NUM_REGISTERS for i in range(1, NUM_SLAVES + 1)}

# 锁，用于线程安全
lock = threading.Lock()

# 创建 Modbus TCP 从站
def create_modbus_server():
    server = modbus_tcp.TcpServer(address="0.0.0.0", port=502)
    server.start()
    for slave_id in range(1, NUM_SLAVES + 1):
        server.add_slave(slave_id)
        server.get_slave(slave_id).add_block("holding_registers", cst.HOLDING_REGISTERS, 0, NUM_REGISTERS)
    print("Modbus TCP server is running...")
    return server

# 更新 Modbus 寄存器
def update_registers(slave_id, data_type, reg_addr, values):
    try:
        with lock:
            if slave_id in slave_data:
                if data_type == 0:  # 写单个寄存器
                    if 0 <= reg_addr < NUM_REGISTERS:
                        slave_data[slave_id][reg_addr] = int(values[0])
                        print(f"Updated slave {slave_id}, register {reg_addr} with value {values[0]}")
                elif data_type == 1:  # 写多个寄存器
                    for i, value in enumerate(values):
                        if 0 <= reg_addr + i < NUM_REGISTERS:
                            slave_data[slave_id][reg_addr + i] = int(value) 
                    print(f"Updated slave {slave_id}, multiple registers starting at {reg_addr}")
    except Exception as e:
        print(f"Error updating registers: {e}")

# 接收并处理 socket 数据
def process_socket_data(data):
    try:
        parts = data.split(',')
        if len(parts) < 4:
            print(f"Invalid data received: {data}")
            return

        slave_id = int(parts[0])
        data_type = int(parts[1])
        reg_addr = int(parts[2])
        values = [int(v) for v in parts[3:]]

        update_registers(slave_id, data_type, reg_addr, values)
    except ValueError as e:
        print(f"Error processing data: {e}")

# Socket 服务器线程
def socket_server_thread():
    host = "0.0.0.0"
    port = 10351
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((host, port))
    server_socket.listen(5)

    print(f"Socket server listening on {host}:{port}...")

    while True:
        client_socket, client_address = server_socket.accept()
        print(f"Connection from {client_address}")

        threading.Thread(target=handle_client, args=(client_socket,)).start()

# 处理每个客户端连接
def handle_client(client_socket):
    with client_socket:
        data = '0,0,0,0' # 循环外定义data，以便断连后能读上次data
        while True:
            try:
                data = client_socket.recv(1024).decode('utf-8').strip()
                if not data:
                    break
                print(f"Received data: {data}")
                process_socket_data(data)
            except ConnectionResetError:
                print("Client disconnected")
                # 断连置0
                parts = data.split(',')
                newdata = parts[0]+','+parts[1]+','+parts[2]
                for i in range(3,len(parts)):
                    newdata += ',0'
                process_socket_data(newdata)
                break

# 定期将数据写入 Modbus 寄存器
def sync_modbus_registers(server:modbus_tcp.TcpServer):
    while True:
        with lock:
            for slave_id, registers in slave_data.items():
                try:
                    slave = server.get_slave(slave_id)
                    slave.set_values("holding_registers", 0, registers)
                except ModbusError as e:
                    print(f"Modbus error: {e}")
        time.sleep(0.1)

# 主函数
def main():
    # 创建 Modbus 从站服务器
    modbus_server = create_modbus_server()

    # 启动 Socket 服务器线程
    threading.Thread(target=socket_server_thread, daemon=True).start()

    # 定期同步数据到 Modbus 寄存器
    threading.Thread(target=sync_modbus_registers, args=(modbus_server,), daemon=True).start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Shutting down...")
        modbus_server.stop()

if __name__ == "__main__":
    main()
