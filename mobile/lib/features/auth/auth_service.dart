import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../../core/config/api_config.dart';
class AuthService{
 final Dio dio=Dio();final FlutterSecureStorage storage;
 AuthService(this.storage);
 Future<void> login(String email,String password) async {final r=await dio.post('${ApiConfig.baseUrl}/auth/login',data:{'email':email,'password':password});await storage.write(key:'access_token',value:r.data['access_token']);await storage.write(key:'refresh_token',value:r.data['refresh_token']);}
 Future<void> logout() async {final token=await storage.read(key:'refresh_token');await dio.post('${ApiConfig.baseUrl}/auth/logout',data:{'refresh_token':token});await storage.deleteAll();}
}
