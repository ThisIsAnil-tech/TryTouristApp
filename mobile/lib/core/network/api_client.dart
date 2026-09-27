import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../config/api_config.dart';

class ApiClient {
  final Dio dio = Dio(BaseOptions(baseUrl:ApiConfig.baseUrl,headers:{'Content-Type':'application/json'}));
  final FlutterSecureStorage storage;
  ApiClient(this.storage){dio.interceptors.add(InterceptorsWrapper(onRequest:(o,h) async {final t=await storage.read(key:'access_token');if(t!=null)o.headers['Authorization']='Bearer $t';h.next(o);},onError:(e,h)=>h.next(e)));}
}
